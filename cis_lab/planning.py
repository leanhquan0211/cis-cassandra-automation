"""Build supported, bounded changes from exact audit evidence and current state."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import uuid
from config.render import load_mapping
from cis_lab.inputs import (
    digest,
    load_credentials,
    nodes_from_inventory,
    write_json,
    source_manifest,
)
from cis_lab.registry import select, CONTROLS
from cis_lab.transport import SSHTransport
from cis_lab.validation import validate_results, validate_document


# Xác minh bằng chứng, nguồn, hash và tuổi của lượt audit đầu vào.
def audit_source(input_path):
    path = Path(input_path)
    if path.is_dir():
        folder = path
    else:
        pointer = json.loads(path.read_text())
        folder = Path(pointer["audit_dir"])
    meta = json.loads((folder / "run.json").read_text())
    if meta["results_sha256"] != digest(folder / "results.json"):
        raise ValueError("Audit provenance mismatch")
    if path.is_file() and (
        pointer["run_id"] != meta["run_id"]
        or pointer["results_sha256"] != meta["results_sha256"]
    ):
        raise ValueError("Stale remediation input")
    rows = validate_results(json.loads((folder / "results.json").read_text()))
    if not rows or {r["run_id"] for r in rows} != {meta["run_id"]}:
        raise ValueError("Invalid audit run")
    return folder, meta, rows


# Tạo transport từ inventory và credential đã ràng buộc với run.
def transport_for(
    meta,
    credentials_file,
    *,
    become,
    ssh_config=None,
    check_source=True,
    check_policy=True,
):
    inventory, nodes, _ = nodes_from_inventory(meta["inventory"])
    if check_policy and Path(meta["policy_ref"]).is_file():
        policy = load_mapping(meta["policy_ref"])
    else:
        policy = {}
    if digest(meta["inventory"]) != meta["inventory_sha256"] or (
        check_policy and digest(meta["policy_ref"]) != meta["policy_sha256"]
    ):
        raise ValueError("Policy or inventory changed since audit")
    if check_source and source_manifest() != meta["source_hashes"]:
        raise ValueError("Source changed since audit")
    platform = meta.get("service_identity") or policy.get("platform", {})
    credentials = load_credentials(credentials_file)
    if not credentials:
        raise ValueError(
            "Live mutation needs the operator CQL identity to fence member access"
        )
    transport = SSHTransport(
        nodes,
        credentials=credentials,
        become=become,
        ssh_config=ssh_config,
        timeout=360,
        service_user=platform.get("dedicated_user", "cassandra"),
        service_group=platform.get("dedicated_group", "cassandra"),
    )
    import hashlib

    if (
        check_source
        and hashlib.sha256(transport.bundle).hexdigest() != meta["source_bundle_sha256"]
    ):
        raise ValueError("Source changed since audit. Collect a fresh run.")
    return transport, nodes, policy


# Chọn phát hiện và lập action, ghi rõ mọi điều kiện blocked.
def build_plan(
    input_path,
    output,
    *,
    kind="remediation",
    controls=None,
    targets=None,
    credentials_file=None,
    become=False,
    ssh_config=None,
    ttl=300,
    remediation_inputs=None,
):
    from cis_lab.remediation_support import (
        load_inputs,
        options,
        RemediationInputError,
        CQL_CONTROLS,
    )

    if kind not in {"fault", "remediation"} or not 180 <= ttl <= 900:
        raise ValueError("Invalid operation or recovery TTL")
    folder, meta, rows = audit_source(input_path)
    plan_id = uuid.uuid4().hex
    if controls:
        chosen = select(controls=controls)
    else:
        chosen = [CONTROLS[c] for c in meta["controls"]]
    if any(c.id not in meta["controls"] for c in chosen):
        raise ValueError("Selected control was not audited")
    if isinstance(targets, str):
        chosen_targets = targets.split(",")
    else:
        chosen_targets = targets
    if chosen_targets and set(chosen_targets) - set(meta["node_targets"]):
        raise ValueError("Target not covered by audit")
    policy = load_mapping(meta["policy_ref"])
    if digest(meta["policy_ref"]) != meta["policy_sha256"]:
        raise ValueError("Policy changed after audit")
    _, nodes, _ = nodes_from_inventory(meta["inventory"])
    private = load_inputs(remediation_inputs)
    actions = []
    skipped = []
    blocked = []
    for control in chosen:
        module = control.implementation(kind)
        capability = module.CAPABILITY
        relevant = [r for r in rows if r["control_id"] == control.id]
        if not capability["supported"]:
            skipped.append({"control_id": control.id, "reason": capability["reason"]})
            continue
        technical = {r["technical_status"] for r in relevant}
        if kind == "fault" and technical != {"PASS"}:
            skipped.append(
                {"control_id": control.id, "reason": "Fault needs technical PASS"}
            )
            continue
        if kind == "remediation" and not technical & {"FAIL", "NEEDS_REVIEW"}:
            skipped.append(
                {
                    "control_id": control.id,
                    "reason": "No actionable technical finding; review pending is not configuration drift",
                }
            )
            continue
        if "ERROR" in technical:
            blocked.append(
                {
                    "control_id": control.id,
                    "reason": "Resolve collection ERROR and collect a new run before planning changes",
                }
            )
            continue
        try:
            cql_fault = kind == "fault" and control.id in {"3.1", "3.3"}
            global_cql = (
                kind == "remediation" and control.id in CQL_CONTROLS
            ) or cql_fault
            if global_cql:
                if not meta["complete_inventory"]:
                    raise RemediationInputError(
                        "Cluster-wide role changes require a complete inventory audit"
                    )
                captures = [
                    json.loads(
                        (
                            folder / "evidence" / (n + "-" + control.id + ".json")
                        ).read_text()
                    )
                    for n in meta["node_targets"]
                ]
                if any(c.get("ok") is not True for c in captures):
                    raise RemediationInputError("Collect complete CQL evidence first")
                if control.id != "3.2":
                    identities = {c["data"].get("host_id") for c in captures}
                    if (
                        None in identities
                        or len(identities) != len(captures)
                        or any(
                            not identities <= set(c["data"].get("cluster_hosts", []))
                            for c in captures
                        )
                    ):
                        raise RemediationInputError(
                            "CQL endpoints do not prove a complete common cluster"
                        )
                    stable = {
                        json.dumps(
                            {
                                k: c["data"].get(k)
                                for k in ("roles", "permissions", "cluster_name")
                            },
                            sort_keys=True,
                        )
                        for c in captures
                    }
                    if len(stable) != 1:
                        raise RemediationInputError(
                            "Role inventories differ between endpoints"
                        )
                if cql_fault:
                    coordinator = sorted(meta["node_targets"])[0]
                    if chosen_targets and coordinator not in chosen_targets:
                        raise RemediationInputError(
                            "CQL faults must use coordinator " + coordinator
                        )
                    candidate_targets = [coordinator]
                else:
                    candidate_targets = [(chosen_targets or meta["node_targets"])[0]]
            elif kind == "remediation" and control.id == "5.1":
                if not meta["complete_inventory"] or (
                    chosen_targets and set(chosen_targets) != set(meta["node_targets"])
                ):
                    raise RemediationInputError(
                        "Inter-node TLS rollout must cover every inventory node"
                    )
                captures = [
                    json.loads((folder / "evidence" / (n + "-5.1.json")).read_text())
                    for n in meta["node_targets"]
                ]
                if {
                    c.get("data", {}).get("internode_encryption") for c in captures
                } != {"none"}:
                    raise RemediationInputError(
                        "Mixed existing TLS modes need an explicitly reviewed migration; this backend migrates a uniform plaintext cluster"
                    )
                candidate_targets = list(meta["node_targets"])
            else:
                if control.scope == "node":
                    candidate_targets = [
                        r["target"] for r in relevant if r["scope"] == "node"
                    ]
                else:
                    candidate_targets = list(meta["node_targets"])
            for target in candidate_targets:
                if chosen_targets and target not in chosen_targets:
                    continue
                row = next((r for r in relevant if r["target"] == target), relevant[0])
                if (
                    kind == "remediation"
                    and not global_cql
                    and row["technical_status"] not in {"FAIL", "NEEDS_REVIEW"}
                ):
                    continue
                capture = json.loads(
                    (
                        folder / "evidence" / (target + "-" + control.id + ".json")
                    ).read_text()
                )
                if capture.get("ok") is not True:
                    raise RemediationInputError("Missing evidence for the target")
                inputs = options(private, control.id, target, nodes[target])
                if kind == "remediation":
                    parameters = module.plan(capture["data"], policy, inputs)
                else:
                    parameters = module.plan(
                        {**capture["data"], "_fault_id": plan_id}, policy
                    )
                actions.append(
                    {
                        "control_id": control.id,
                        "target": target,
                        "parameters": parameters,
                        "signed_approval_required": capability.get(
                            "signed_approval_required", False
                        ),
                    }
                )
            if kind == "remediation" and control.id == "5.1":
                authorities = {
                    a["parameters"]["materials"]["ca_certificate"]["sha256"]
                    for a in actions
                    if a["control_id"] == "5.1"
                }
                if len(authorities) != 1:
                    raise RemediationInputError(
                        "Use a common reviewed CA bundle on all nodes for inter-node TLS"
                    )
        except (RemediationInputError, NotImplementedError) as error:
            actions = [a for a in actions if a["control_id"] != control.id]
            blocked.append({"control_id": control.id, "reason": str(error)})
    from cis_lab.remediation_support import CQL_CONTROLS

    cql = [a for a in actions if a["control_id"] in CQL_CONTROLS]
    if (
        kind == "remediation"
        and cql
        and (
            len({a["control_id"] for a in cql}) > 1
            or any(a["control_id"] not in CQL_CONTROLS for a in actions)
        )
    ):
        blocked.append(
            {
                "control_id": "stage",
                "reason": "Apply CQL controls one stage at a time: 3.1, then 3.2, then 3.3/3.7/3.8, with a fresh audit between stages",
            }
        )
    cql_fault_plan = kind == "fault" and any(
        a["control_id"] in {"3.1", "3.3"} for a in actions
    )
    if cql_fault_plan and any(a["control_id"] not in {"3.1", "3.3"} for a in actions):
        blocked.append(
            {
                "control_id": "stage",
                "reason": "Run CQL faults 3.1/3.3 separately from logging/audit faults",
            }
        )
    if any(a["control_id"] == "5.1" for a in actions) and any(
        a["control_id"] != "5.1" for a in actions
    ):
        blocked.append(
            {
                "control_id": "stage",
                "reason": "Select inter-node TLS 5.1 as a separate complete-cluster rollout",
            }
        )
    now = datetime.now(timezone.utc)
    plan = {
        "schema_version": "2.0",
        "id": plan_id,
        "kind": kind,
        "engine": (
            "cql_fault"
            if cql_fault_plan
            else ("general" if kind == "remediation" else "logging")
        ),
        "created_at_utc": now.isoformat(),
        "expires_at_utc": (
            now + timedelta(minutes=60 if kind == "remediation" else 15)
        ).isoformat(),
        "source_audit": str(folder.resolve()),
        "source_run": meta,
        "actions": actions,
        "skipped": skipped,
        "blocked": blocked,
        "ttl": ttl,
        "test_only": meta["source_mode"] != "ssh",
        "expected": {},
        "peer_expected": {},
        "remediation_inputs": (
            {
                "path": str(Path(remediation_inputs).resolve()),
                "sha256": digest(remediation_inputs),
            }
            if remediation_inputs
            else None
        ),
        "risk": "Apply only reviewed actions. Version/auth/TLS/OS/CQL changes can restart services and require private inputs. Existing member access is protected.",
        "recovery": "Private journals and file rollback. Package/CQL/SSTable side effects can require operator recovery; never claim a rollback that was not verified.",
    }
    if not plan["test_only"] and actions and not blocked:
        from cis_lab.provenance import verify

        verify(folder, meta)
        if now - datetime.fromisoformat(
            meta["timestamp_utc"].replace("Z", "+00:00")
        ) > timedelta(minutes=15):
            raise ValueError("Audit too old. Collect a fresh audit.")
        transport, nodes, _ = transport_for(
            meta, credentials_file, become=become, ssh_config=ssh_config
        )
        inspect_targets = (
            sorted(nodes) if cql_fault_plan else sorted({a["target"] for a in actions})
        )
        for target in inspect_targets:
            current = transport.request(
                target,
                operation=(
                    "inspect-cql-fault"
                    if cql_fault_plan
                    else (
                        "inspect-general" if plan["engine"] == "general" else "inspect"
                    )
                ),
            )
            if cql_fault_plan and (
                current["active_logging_fault"] or current["active_cql_fault"]
            ):
                raise ValueError(
                    "Finish the active fault on every node before a CQL fault"
                )
            original = meta["node_metadata"][target]
            for action in (
                a
                for a in actions
                if (a["target"] == target or cql_fault_plan)
                and a["control_id"] in CQL_CONTROLS - {"3.2"}
            ):
                from cis_lab.control_utils import role_state_sha256

                audited = json.loads(
                    (
                        folder
                        / "evidence"
                        / (target + "-" + action["control_id"] + ".json")
                    ).read_text()
                )["data"]
                if role_state_sha256(current["role_state"]) != role_state_sha256(
                    audited
                ):
                    raise ValueError("Role state changed after audit")
            for key in (
                "config_sha256",
                "logback_sha256",
                "logback_path",
                "machine_id",
            ):
                if current[key] != original[key]:
                    raise ValueError("Node changed after audit")
            if (
                original.get("runtime_levels") is not None
                and current["runtime_levels"] != original["runtime_levels"]
            ):
                raise ValueError("Logging changed after audit")
            if cql_fault_plan:
                plan["peer_expected"][target] = current
            if target in {action["target"] for action in actions}:
                plan["expected"][target] = current
    validate_document(plan, "plan-v2")
    write_json(output, plan)
    return plan
