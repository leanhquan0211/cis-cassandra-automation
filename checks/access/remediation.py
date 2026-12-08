"""Prepare and verify an approved TV3 table-permission revocation."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess

from .common import validate_results
from .controls.cis_3_3_privileges import evaluate_privileges
from .controls.cis_3_8_superusers import evaluate_superusers
from .policy import parse_yaml, policy_problem, role_closures
from .remote_probe import revoke_statement, role_state_sha256

SIGNATURE_NAMESPACE = "cis-cassandra-tv3-revoke"


class RemediationError(ValueError):
    pass


def digest(content):
    return hashlib.sha256(content).hexdigest()


def timestamp(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() != timezone.utc.utcoffset(None):
        raise RemediationError("Approval timestamps must be UTC")
    return parsed


def write_new_json(path, value):
    with Path(path).open("x") as output:
        json.dump(value, output, ensure_ascii=False, sort_keys=True, indent=2)
        output.write("\n")


def audit_metadata(run_id, endpoint, inventory_bytes, policy_bytes, results_path, roles_path):
    return {
        "schema_version": "1.0", "source_mode": "ssh", "run_id": run_id, "endpoint": endpoint,
        "inventory_sha256": digest(inventory_bytes), "policy_sha256": digest(policy_bytes),
        "results_sha256": digest(results_path.read_bytes()),
        "roles_sha256": digest(roles_path.read_bytes()) if roles_path.is_file() else None,
    }


def simulate_revocation(observation, policy, grant, now):
    revoke_statement(grant)
    roles, closures = role_closures(observation)
    role = grant["role"]
    if role not in closures or any(roles[parent]["is_superuser"] for parent in closures[role]):
        raise RemediationError("The grant holder must be an existing non-superuser role")
    status, actual, *_ = evaluate_privileges(observation, policy, now)
    if status != "FAIL" or evaluate_superusers(observation, policy, now)[0] != "PASS":
        raise RemediationError("A current excess-grant finding and an approved superuser state are required")
    findings = actual["violations"]
    if not findings or any(
        finding["kind"] != "excess_permission"
        or {key: finding[key] for key in ("resource", "permission")} | {"role": finding["granted_to"]} != grant
        for finding in findings
    ):
        raise RemediationError("The observed role drift must be limited to one excessive explicit grant")
    if observation["permissions"].count(grant) != 1:
        raise RemediationError("The explicit grant must occur exactly once")
    after = dict(observation, permissions=[row for row in observation["permissions"] if row != grant])
    if evaluate_privileges(after, policy, now)[0] != "PASS":
        raise RemediationError("Removing the grant would leave an unresolved or missing permission")
    return after


def build_revoke_plan(audit_dir, policy_bytes, now=None):
    now = now or datetime.now(timezone.utc)
    root = Path(audit_dir)
    meta = json.loads((root / "run.json").read_bytes())
    endpoint = meta["endpoint"]
    if not isinstance(endpoint, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", endpoint):
        raise RemediationError("Invalid audited SSH endpoint")
    results = (root / "results.json").read_bytes()
    roles = (root / "evidence" / (endpoint + "-roles.json")).read_bytes()
    if (meta["schema_version"], meta["source_mode"]) != ("1.0", "ssh") or (
        meta["results_sha256"], meta["roles_sha256"], meta["policy_sha256"]
    ) != (digest(results), digest(roles), digest(policy_bytes)):
        raise RemediationError("Audit artifacts or policy fail provenance checks")
    rows = validate_results(json.loads(results))
    if {row["run_id"] for row in rows} != {meta["run_id"]} or {row["owner"] for row in rows} != {"TV3"}:
        raise RemediationError("Expected one standalone TV3 audit")
    policy = parse_yaml(policy_bytes)
    observation = json.loads(roles)
    if observation.get("cassandra_version") != "4.0.19" or not observation.get("host_id"):
        raise RemediationError("Cassandra 4.0.19 baseline or endpoint identity is missing")
    finding = [row for row in rows if row["control_id"] == "3.3" and row["status"] == "FAIL"]
    if len(finding) != 1:
        raise RemediationError("One audited 3.3 FAIL is required")
    status, actual, expected, _ = evaluate_privileges(observation, policy, now)
    if status != "FAIL" or (actual, expected) != (finding[0]["actual"], finding[0]["expected"]):
        raise RemediationError("Audit finding cannot be reproduced from saved evidence and current policy")
    first = actual["violations"][0]
    if first["kind"] != "excess_permission":
        raise RemediationError("No supported excessive explicit grant")
    grant = {"role": first["granted_to"], "resource": first["resource"], "permission": first["permission"]}
    after = simulate_revocation(observation, policy, grant, now)
    return {"schema_version": "1.0", "owner": "Doan Van Tai", "source_mode": "ssh",
            "created_at_utc": now.isoformat(), "source_audit": meta, "cluster_name": observation["cluster_name"],
            "host_id": observation["host_id"], "endpoint_address": observation["endpoint"],
            "operation": {"grant": grant, "before_sha256": role_state_sha256(observation),
                          "after_sha256": role_state_sha256(after)}}


def approval_template(plan_bytes):
    return {"schema_version": "1.0", "plan_sha256": digest(plan_bytes), "approved_by": "",
            "approved_at_utc": "", "expires_at_utc": "", "reason": "", "test_only": True}


def verify_approval(plan_bytes, approval_bytes, signature, allowed_signers, now):
    approval = json.loads(approval_bytes)
    approver = approval["approved_by"]
    if (set(approval) != set(approval_template(plan_bytes)) or approval["schema_version"] != "1.0"
            or approval["test_only"] is not False or approval["plan_sha256"] != digest(plan_bytes)
            or not isinstance(approver, str) or not re.fullmatch(r"[A-Za-z0-9_.@+-]+", approver)
            or not isinstance(approval["reason"], str) or not approval["reason"].strip()):
        raise RemediationError("Approval must bind this exact plan and name a trusted reviewer and rationale")
    plan = json.loads(plan_bytes)
    if not timestamp(plan["created_at_utc"]) <= timestamp(approval["approved_at_utc"]) <= now < timestamp(approval["expires_at_utc"]):
        raise RemediationError("Approval is not currently valid")
    verified = subprocess.run(
        ["ssh-keygen", "-Y", "verify", "-f", str(allowed_signers), "-I", approver,
         "-n", SIGNATURE_NAMESPACE, "-s", str(signature)],
        input=approval_bytes, capture_output=True, timeout=10,
    )
    if verified.returncode:
        raise RemediationError("Reviewer signature or trust configuration was rejected")
    return approval


def apply_revocation(plan_bytes, approval_bytes, signature, allowed_signers, inventory_bytes, policy_bytes, collector, now=None):
    now = now or datetime.now(timezone.utc)
    approval = verify_approval(plan_bytes, approval_bytes, signature, allowed_signers, now)
    plan = json.loads(plan_bytes)
    meta = plan["source_audit"]
    if ((plan["schema_version"], plan["source_mode"], meta["source_mode"]) != ("1.0", "ssh", "ssh")
            or meta["policy_sha256"] != digest(policy_bytes) or meta["inventory_sha256"] != digest(inventory_bytes)):
        raise RemediationError("Plan policy, inventory or source does not match")
    policy = parse_yaml(policy_bytes)
    problem = policy_problem(policy, now)
    if problem:
        raise RemediationError(problem)
    endpoint, operation = meta["endpoint"], plan["operation"]
    observation = collector.collect(endpoint, "roles")
    if ((observation["host_id"], observation["cluster_name"], observation["endpoint"], observation["cassandra_version"])
            != (plan["host_id"], plan["cluster_name"], plan["endpoint_address"], "4.0.19")):
        raise RemediationError("Live Cassandra endpoint does not match the reviewed endpoint")
    state = role_state_sha256(observation)
    if state == operation["after_sha256"]:
        if (operation["grant"] in observation["permissions"] or evaluate_privileges(observation, policy, now)[0] != "PASS"
                or evaluate_superusers(observation, policy, now)[0] != "PASS"):
            raise RemediationError("The expected postcondition is not compliant")
        changed = False
    elif state == operation["before_sha256"]:
        after = simulate_revocation(observation, policy, operation["grant"], now)
        if role_state_sha256(after) != operation["after_sha256"]:
            raise RemediationError("Live evaluation does not reproduce the reviewed postcondition")
        outcome = collector.revoke(endpoint, dict(operation, approval_expires_at_utc=approval["expires_at_utc"]))
        if outcome["host_id"] != plan["host_id"] or outcome["state_sha256"] != operation["after_sha256"]:
            raise RemediationError("The node could not verify the reviewed postcondition")
        changed = outcome["changed"]
    else:
        raise RemediationError("Role state drifted after the audit; create a fresh plan")
    return {"mode": "apply", "changed": changed, "status": "PASS", "plan_sha256": digest(plan_bytes),
            "approval_sha256": digest(approval_bytes), "approved_by": approval["approved_by"], "endpoint": endpoint,
            "postcondition_sha256": operation["after_sha256"], "applied_at_utc": now.isoformat()}
