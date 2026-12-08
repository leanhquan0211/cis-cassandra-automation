"""Regression tests for datacenter evidence, role review and approved revocation."""
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess

import pytest
import yaml

from checks.access.checker import run_all_checks
from checks.access.common import validate_results
from checks.access.evaluator import IncompleteObservation, evaluate_datacenters, evaluate_role_memberships
from checks.access.policy import load_yaml
from checks.access.remediation import (
    SIGNATURE_NAMESPACE, RemediationError, apply_revocation, approval_template, audit_metadata, build_revoke_plan,
    simulate_revocation,
)
from checks.access.remote_probe import revoke_statement, role_state_sha256

NOW = datetime(2026, 12, 6, 12, tzinfo=timezone.utc)
GRANT = {"role": "reader_role", "permission": "MODIFY", "resource": "data/table/cis_demo/items"}
INVENTORY = b"fixture-inventory"


@pytest.fixture
def policy():
    policy = load_yaml(Path(__file__).resolve().parents[3] / "policies/lab.yml")
    policy.update(approved_by="test fixture", approved_at="2026-12-01T00:00:00Z", review_due="2026-12-31")
    policy["access"]["datacenter_probe"] = {"role": "app_reader", "allowed_datacenter": "DC1", "denied_datacenter": "DC2"}
    return policy


@pytest.fixture
def roles(policy):
    return {
        "complete": True, "host_id": "fixture-host", "cluster_name": "FixtureCluster", "endpoint": "192.0.2.1",
        "cassandra_version": "4.0.19",
        "roles": [
            {field: copy.deepcopy(row[field]) for field in ("role", "can_login", "is_superuser", "member_of")}
            for row in policy["access"]["approved_roles"]
        ],
        "permissions": [dict(grant, role=row["role"]) for row in policy["access"]["approved_roles"] for grant in row["permissions"]],
    }


@pytest.fixture
def datacenters():
    shared = {
        "service_active": True, "config_loaded": True, "authenticator": "PasswordAuthenticator",
        "network_authorizer": "CassandraNetworkAuthorizer", "cluster_hosts": ["a", "b"], "probe_role": "app_reader",
    }
    return {"node1": dict(shared, datacenter="DC1", host_id="a", probe_status="ALLOWED"),
            "node2": dict(shared, datacenter="DC2", host_id="b", probe_status="DATACENTER_DENIED")}


@pytest.mark.parametrize(("scenario", "expected"), [
    ("clean", "PASS"), ("default", "FAIL"), ("no_auth", "FAIL"), ("wrong_outcome", "FAIL"),
    ("single_dc", "NEEDS_REVIEW"), ("not_loaded", "NEEDS_REVIEW"), ("different_clusters", "NEEDS_REVIEW"),
    ("wrong_role", "NEEDS_REVIEW"), ("no_policy", "NEEDS_REVIEW"), ("inherited_superuser", "NEEDS_REVIEW"),
])
def test_datacenter_verdicts(policy, datacenters, scenario, expected):
    if scenario == "default":
        datacenters["node2"]["network_authorizer"] = "AllowAllNetworkAuthorizer"
    elif scenario == "no_auth":
        datacenters["node2"]["authenticator"] = "AllowAllAuthenticator"
    elif scenario == "wrong_outcome":
        datacenters["node2"]["probe_status"] = "ALLOWED"
    elif scenario == "single_dc":
        del datacenters["node2"]
    elif scenario == "not_loaded":
        datacenters["node2"]["config_loaded"] = False
    elif scenario == "different_clusters":
        datacenters["node2"]["cluster_hosts"] = ["b"]
    elif scenario == "wrong_role":
        datacenters["node2"]["probe_role"] = "lab_dba"
    elif scenario == "no_policy":
        policy["approved_by"] = None
    elif scenario == "inherited_superuser":
        next(role for role in policy["access"]["approved_roles"] if role["role"] == "app_reader")["member_of"] = ["lab_dba"]
    assert evaluate_datacenters(datacenters, policy, NOW)[0] == expected


def test_generic_cql_failure_is_not_datacenter_denial(policy, datacenters):
    datacenters["node2"]["probe_status"] = "AUTH_FAILED"
    with pytest.raises(IncompleteObservation):
        evaluate_datacenters(datacenters, policy, NOW)


def test_checker_returns_cluster_results_for_new_controls(policy, roles, datacenters):
    rows = validate_results(run_all_checks("node", policy, snapshot={"roles": roles, "datacenter": datacenters}, now=NOW))
    by_control = {row["control_id"]: row for row in rows}
    assert all(by_control[key]["status"] == "PASS" and by_control[key]["scope"] == "cluster" for key in ("3.6", "3.7"))


def test_role_review_distinguishes_transitive_membership_and_login(policy, roles):
    reader = next(role for role in roles["roles"] if role["role"] == "reader_role")
    reader["member_of"] = ["writer_role"]
    reader["can_login"] = True
    status, actual, *_ = evaluate_role_memberships(roles, policy, NOW)
    assert status == "FAIL"
    violations = actual["violations"]
    assert any(v["role"] == "app_reader" and v["kind"] == "effective_memberships" for v in violations)
    assert any(v["role"] == "reader_role" and v["kind"] == "can_login" for v in violations)


@pytest.mark.parametrize("patch", [
    {"resource": "data/keyspace/cis_demo"}, {"resource": "data/table/system_auth/roles"},
    {"role": 'reader_role"; DROP ROLE admin'}, {"permission": "ALL"}, {"role": "cassandra"},
])
def test_revoke_statement_cannot_expand_scope(patch):
    with pytest.raises(ValueError):
        revoke_statement(GRANT | patch)


def test_revocation_rejects_unrelated_role_drift(policy, roles):
    roles["permissions"].append(GRANT)
    roles["roles"][0]["can_login"] = False
    with pytest.raises(RemediationError, match="limited to one excessive"):
        simulate_revocation(roles, policy, GRANT, NOW)


class MemoryCollector:
    def __init__(self, roles):
        self.roles = roles
        self.writes = 0

    def collect(self, endpoint, kind):
        assert (endpoint, kind) == ("node", "roles")
        return self.roles

    def revoke(self, endpoint, operation):
        assert endpoint == "node"
        assert role_state_sha256(self.roles) == operation["before_sha256"]
        self.roles["permissions"].remove(operation["grant"])
        self.writes += 1
        return {"changed": True, "host_id": self.roles["host_id"], "state_sha256": role_state_sha256(self.roles)}


def approved_plan(tmp_path, policy, roles):
    roles["permissions"].append(GRANT)
    policy_bytes = yaml.safe_dump(policy).encode()
    rows = run_all_checks("node", policy, snapshot={"roles": roles}, now=NOW, run_id="fixture-run")
    results, evidence = tmp_path / "results.json", tmp_path / "evidence" / "node-roles.json"
    evidence.parent.mkdir()
    results.write_text(json.dumps(rows))
    evidence.write_text(json.dumps(roles))
    meta = audit_metadata("fixture-run", "node", INVENTORY, policy_bytes, results, evidence)
    (tmp_path / "run.json").write_text(json.dumps(meta))
    plan = build_revoke_plan(tmp_path, policy_bytes, now=NOW)
    return json.dumps(plan).encode(), policy_bytes


@pytest.fixture
def signed_approval(tmp_path, policy, roles):
    if shutil.which("ssh-keygen") is None:
        pytest.skip("OpenSSH ssh-keygen is unavailable")
    plan, policy_bytes = approved_plan(tmp_path, policy, roles)
    approval = approval_template(plan)
    approval.update(approved_by="reviewer", approved_at_utc=NOW.isoformat(), expires_at_utc="2026-12-06T13:00:00+00:00",
                    reason="Unit-test only: synthetic grant and transport", test_only=False)
    key, trusted, document = (tmp_path / name for name in ("key", "trusted-signers", "approval.json"))
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True)
    trusted.write_text("reviewer " + key.with_suffix(".pub").read_text())
    document.write_text(json.dumps(approval))
    subprocess.run(["ssh-keygen", "-Y", "sign", "-q", "-f", str(key), "-n", SIGNATURE_NAMESPACE, str(document)], check=True)
    return plan, document.read_bytes(), document.with_suffix(".json.sig"), trusted, policy_bytes


def test_signed_revocation_writes_once_and_retries_without_effect(signed_approval, roles):
    plan, approval, signature, trusted, policy_bytes = signed_approval
    collector = MemoryCollector(roles)
    assert apply_revocation(plan, approval, signature, trusted, INVENTORY, policy_bytes, collector, NOW)["changed"] is True
    assert apply_revocation(plan, approval, signature, trusted, INVENTORY, policy_bytes, collector, NOW)["changed"] is False
    assert collector.writes == 1


@pytest.mark.parametrize(("tamper", "message"), [
    ("plan", "exact plan"), ("signature", "signature"), ("inventory", "inventory"), ("state", "drifted"),
    ("endpoint", "endpoint"), ("template", "exact plan"), ("expired", "currently valid"),
])
def test_remediation_rejects_unapproved_or_stale_changes(signed_approval, roles, tamper, message):
    plan, approval, signature, trusted, policy_bytes = signed_approval
    inventory, now = INVENTORY, NOW
    if tamper == "plan":
        plan += b"\n"
    elif tamper == "signature":
        approval += b"\n"
    elif tamper == "inventory":
        inventory += b"\n"
    elif tamper == "state":
        roles["roles"][0]["can_login"] = False
    elif tamper == "endpoint":
        roles["host_id"] = "different-host"
    elif tamper == "template":
        approval = json.dumps(approval_template(plan)).encode()
    elif tamper == "expired":
        now = NOW.replace(hour=14)
    collector = MemoryCollector(roles)
    with pytest.raises(RemediationError, match=message):
        apply_revocation(plan, approval, signature, trusted, inventory, policy_bytes, collector, now)
    assert collector.writes == 0
