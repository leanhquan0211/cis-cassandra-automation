"""Only execute an exact fresh plan after explicit operator authorization."""

from datetime import datetime, timezone
import getpass
import json
from pathlib import Path
import sys
import uuid
from cis_lab.inputs import digest, write_json
from cis_lab.planning import transport_for
from cis_lab.validation import validate_document


# Only Cassandra's first default role may appear while enabling built-in auth.
def accepts_auth_schema_initialization(previous, current):
    before = previous.get("role_state", {})
    after = current.get("role_state", {})
    if (
        before.get("auth_schema_absent") is not True
        or before.get("roles")
        or before.get("permissions")
    ):
        return False
    expected = [
        {"role": "cassandra", "is_superuser": True, "can_login": True, "member_of": []}
    ]
    if after.get("roles") != expected or after.get("permissions"):
        return False
    if any(
        before.get(k) != after.get(k)
        for k in ("host_id", "cluster_name", "cassandra_version")
    ):
        return False
    return {
        k: v for k, v in previous.items() if k not in {"role_state", "roles_sha256"}
    } == {k: v for k, v in current.items() if k not in {"role_state", "roles_sha256"}}


# Yêu cầu xác nhận terminal hoặc approval ký đúng với plan.
def authorize(plan, path, *, approval=None, signature=None, allowed_signers=None):
    if any(a.get("signed_approval_required") for a in plan["actions"]):
        if not (approval and signature and allowed_signers):
            raise ValueError(
                "Sensitive remediation requires signed approval and trusted signers"
            )
        from cis_lab.authorization import verify as verify_approval

        return (
            verify_approval(
                Path(path).read_bytes(),
                Path(approval).read_bytes(),
                signature,
                allowed_signers,
                datetime.now(timezone.utc),
            ),
            True,
        )
    if approval:
        # File-based approval also requires a verifiable signature, never a boolean JSON alone.
        if not (signature and allowed_signers):
            raise ValueError("File approval requires a trusted signature")
        from cis_lab.authorization import verify as verify_approval

        return (
            verify_approval(
                Path(path).read_bytes(),
                Path(approval).read_bytes(),
                signature,
                allowed_signers,
                datetime.now(timezone.utc),
            ),
            True,
        )
    if not sys.stdin.isatty():
        raise ValueError("Interactive confirmation or signed approval is required")
    token = "APPLY " + digest(path)[:12]
    print("Kế hoạch:", path)
    for action in plan["actions"]:
        print(action["target"], action["control_id"], action["parameters"])
    print(plan["risk"])
    print("Gõ " + token + " để xác nhận đúng kế hoạch này. Enter để hủy.")
    if input("> ").strip() != token:
        raise ValueError("Cancelled. No node changes.")
    return {
        "approved_by": getpass.getuser(),
        "approved_at_utc": datetime.now(timezone.utc).isoformat(),
        "expires_at_utc": plan["expires_at_utc"],
        "plan_sha256": digest(path),
        "confirmation": "terminal",
        "identity_verification": "Operator assertion, not cryptographic identity",
    }, False


# Kiểm tra plan còn hợp lệ rồi thực hiện tuần tự các thao tác.
def apply(
    plan_path,
    *,
    out,
    credentials_file,
    become=False,
    ssh_config=None,
    approval=None,
    signature=None,
    allowed_signers=None,
    remediation_inputs=None,
    next_credentials_file=None,
):
    if Path(out).exists():
        raise ValueError("Use a new execution receipt")
    plan_path = Path(plan_path)
    fingerprint = digest(plan_path)
    plan = validate_document(json.loads(plan_path.read_text()), "plan-v2")
    if (
        plan.get("schema_version") != "2.0"
        or plan.get("test_only")
        or plan["source_run"].get("source_mode") != "ssh"
    ):
        raise ValueError("A live provenance-bound plan is required")
    now = datetime.now(timezone.utc)
    if (
        not datetime.fromisoformat(plan["created_at_utc"])
        <= now
        < datetime.fromisoformat(plan["expires_at_utc"])
    ):
        raise ValueError("Plan is expired")
    if not plan["actions"]:
        raise ValueError("No supported actions to execute")
    if plan.get("blocked"):
        raise ValueError(
            "Resolve blocked inputs or select a ready remediation stage before apply"
        )
    source = Path(plan["source_audit"])
    if digest(source / "results.json") != plan["source_run"]["results_sha256"]:
        raise ValueError("Audit bytes changed")
    if json.loads((source / "run.json").read_text()) != plan["source_run"]:
        raise ValueError("Audit metadata changed")
    from cis_lab.provenance import verify

    verify(source, plan["source_run"])
    subjects = {(a["control_id"], a["target"]) for a in plan["actions"]}
    if len(subjects) != len(plan["actions"]):
        raise ValueError("Duplicate mutation actions")
    if set(plan["expected"]) != {a["target"] for a in plan["actions"]}:
        raise ValueError("Mutation states do not cover exactly the plan targets")
    if plan["kind"] == "fault" and any(
        a["control_id"] not in {"3.1", "3.3", "4.1", "4.2"} for a in plan["actions"]
    ):
        raise ValueError("Unsafe fault control")
    from cis_lab.registry import CONTROLS

    if any(
        CONTROLS[a["control_id"]]
        .implementation(plan["kind"])
        .CAPABILITY.get("signed_approval_required")
        and a.get("signed_approval_required") is not True
        for a in plan["actions"]
    ):
        raise ValueError("Signed approval requirement cannot be removed")
    transport, nodes, policy = transport_for(
        plan["source_run"], credentials_file, become=become, ssh_config=ssh_config
    )
    from cis_lab.remediation_support import load_inputs, options, resolve_secret

    private = load_inputs(remediation_inputs)
    reference = plan.get("remediation_inputs")
    if reference:
        if not remediation_inputs or digest(remediation_inputs) != reference["sha256"]:
            raise ValueError("Private remediation inputs changed since plan")
    elif remediation_inputs:
        raise ValueError("Plan did not bind these private inputs")
    general = plan.get("engine") == "general"
    cql_fault = plan.get("engine") == "cql_fault"
    if plan["kind"] == "fault":
        fault_controls = {a["control_id"] for a in plan["actions"]}
        expected_engine = "cql_fault" if fault_controls <= {"3.1", "3.3"} else "logging"
        if plan["engine"] != expected_engine or (
            fault_controls & {"3.1", "3.3"} and fault_controls - {"3.1", "3.3"}
        ):
            raise ValueError("Fault engine or stage does not match its controls")
    if cql_fault:
        coordinator = sorted(nodes)[0]
        if (
            plan["kind"] != "fault"
            or not plan["source_run"]["complete_inventory"]
            or set(plan.get("peer_expected", {})) != set(nodes)
            or {a["target"] for a in plan["actions"]} != {coordinator}
        ):
            raise ValueError(
                "CQL fault requires every peer and the canonical coordinator"
            )
    inspect_operation = (
        "inspect-cql-fault"
        if cql_fault
        else ("inspect-general" if general else "inspect")
    )
    for action in plan["actions"]:
        from cis_lab.registry import CONTROLS

        control = CONTROLS[action["control_id"]]
        capture = json.loads(
            (
                source / "evidence" / (action["target"] + "-" + control.id + ".json")
            ).read_text()
        )
        if plan["kind"] == "remediation":
            expected = control.implementation(plan["kind"]).plan(
                capture["data"],
                policy,
                options(private, control.id, action["target"], nodes[action["target"]]),
            )
        else:
            expected = control.implementation(plan["kind"]).plan(
                {**capture["data"], "_fault_id": plan["id"]}, policy
            )
        if expected != action["parameters"]:
            raise ValueError("Action differs from the audited operation")
    accepted, signed = authorize(
        plan,
        plan_path,
        approval=approval,
        signature=signature,
        allowed_signers=allowed_signers,
    )
    if digest(plan_path) != fingerprint:
        raise ValueError("Plan changed during authorization")
    if cql_fault:
        for peer, expected_peer in plan["peer_expected"].items():
            fresh = transport.request(peer, operation=inspect_operation)
            if (
                fresh != expected_peer
                or fresh["active_logging_fault"]
                or fresh["active_cql_fault"]
            ):
                raise ValueError("A CQL peer drifted or has an active fault")
    # Check every node before making the first change.
    for target, state in plan["expected"].items():
        if transport.request(target, operation=inspect_operation) != state:
            raise ValueError("Node drifted since plan")
    handoff = None
    if general and transport.credentials.get("username") == "cassandra":
        for action in plan["actions"]:
            parameters = action["parameters"]
            admin = next(
                (
                    op
                    for op in parameters.get("operations", [])
                    if op["operation"] == "ensure_admin"
                ),
                None,
            )
            if admin:
                handoff = (admin["role"], admin["password_secret"])
            elif action["control_id"] == "3.2":
                handoff = (
                    parameters["administrator"],
                    parameters["administrator_password_secret"],
                )
        if handoff:
            if not next_credentials_file:
                raise ValueError(
                    "Provide an outside-repository --next-credentials-file before default administrator changes"
                )
            destination = Path(next_credentials_file).expanduser().resolve()
            if (
                destination.is_relative_to(Path(__file__).resolve().parents[1])
                or destination.exists()
            ):
                raise ValueError(
                    "New credential handoff must be a fresh file outside the repository"
                )
            write_json(
                destination,
                {
                    **transport.credentials,
                    "username": handoff[0],
                    "password": resolve_secret(private, handoff[1]),
                },
            )
    output = Path(out)
    if output.exists():
        raise ValueError("Use a new execution receipt")
    receipt = {
        "schema_version": "2.0",
        "plan_sha256": fingerprint,
        "kind": plan["kind"],
        "operator": getpass.getuser(),
        "authorization": accepted,
        "nodes": {},
        "complete": False,
        "credential_handoff": str(next_credentials_file) if handoff else None,
    }
    write_json(output, receipt)
    try:
        if general and any(a["control_id"] == "5.1" for a in plan["actions"]):
            if {a["control_id"] for a in plan["actions"]} != {"5.1"} or {
                a["target"] for a in plan["actions"]
            } != set(nodes):
                raise ValueError(
                    "Inter-node TLS must be an exclusive complete-cluster stage"
                )
            transport.timeout = 900
            for phase in ("accept", "encrypt", "enforce"):
                for action in plan["actions"]:
                    if datetime.now(timezone.utc) >= min(
                        datetime.fromisoformat(accepted["expires_at_utc"]),
                        datetime.fromisoformat(plan["expires_at_utc"]),
                    ):
                        raise ValueError("Approval expired during TLS rollout")
                    target = action["target"]
                    state = transport.request(target, operation="inspect-general")
                    if phase == "accept" and state != plan["expected"][target]:
                        raise ValueError("TLS node drifted before its first phase")
                    transaction = uuid.uuid4().hex
                    receipt["nodes"].setdefault(target, []).append(
                        {"phase": phase, "transaction": transaction, "state": "PENDING"}
                    )
                    write_json(output, receipt, new=False)
                    result = transport.request(
                        target,
                        operation="execute-general",
                        actions=[action],
                        expected=state,
                        policy=policy,
                        remediation_inputs=private,
                        transaction=transaction,
                        plan_id=plan["id"],
                        tls_phase=phase,
                        signed_approval_verified=signed,
                        approval_expires_at_utc=accepted["expires_at_utc"],
                        peer_ips=[n["ansible_host"] for n in nodes.values()],
                    )
                    receipt["nodes"][target][-1].update(state="COMPLETE", result=result)
                    write_json(output, receipt, new=False)
            receipt["complete"] = True
            return receipt
        for target in sorted({a["target"] for a in plan["actions"]}):
            if datetime.now(timezone.utc) >= min(
                datetime.fromisoformat(plan["expires_at_utc"]),
                datetime.fromisoformat(accepted["expires_at_utc"]),
            ):
                raise ValueError(
                    "Plan or approval expired before the next node operation"
                )
            transaction = uuid.uuid4().hex
            expected_state = plan["expected"][target]
            if general:
                fresh = transport.request(target, operation="inspect-general")
                if fresh != expected_state:
                    if {a["control_id"] for a in plan["actions"]} <= {
                        "2.1",
                        "2.2",
                    } and accepts_auth_schema_initialization(expected_state, fresh):
                        expected_state = fresh
                    else:
                        raise ValueError("Node drifted before its remediation stage")
            receipt["nodes"][target] = {
                "transaction": transaction,
                "state": "PENDING",
                "fault": plan["kind"] == "fault",
            }
            write_json(output, receipt, new=False)
            if general:
                transport.timeout = 7200
            receipt["nodes"][target] = transport.request(
                target,
                operation=(
                    "execute-cql-fault"
                    if cql_fault
                    else ("execute-general" if general else "execute")
                ),
                policy=policy,
                remediation_inputs=private,
                plan_id=plan["id"],
                kind=plan["kind"],
                actions=[a for a in plan["actions"] if a["target"] == target],
                expected=expected_state,
                transaction=transaction,
                ttl=plan["ttl"],
                signed_approval_verified=signed,
                approval_expires_at_utc=accepted["expires_at_utc"],
                peer_ips=[n["ansible_host"] for n in nodes.values()],
            )
        receipt["complete"] = True
        return receipt
    finally:
        write_json(output, receipt, new=False)


# Phục hồi fault từ journal hợp lệ, không ghi đè drift ngoài plan.
def recover(
    plan_path,
    receipt_path,
    target,
    *,
    out,
    credentials_file,
    become=False,
    ssh_config=None,
):
    if Path(out).exists():
        raise ValueError("Use a new recovery receipt")
    plan = validate_document(json.loads(Path(plan_path).read_text()), "plan-v2")
    receipt = json.loads(Path(receipt_path).read_text())
    if (
        receipt["plan_sha256"] != digest(plan_path)
        or plan["test_only"]
        or plan["kind"] != "fault"
    ):
        raise ValueError("Recovery requires the actual live fault receipt")
    entry = receipt.get("nodes", {}).get(target)
    if not entry or not entry.get("fault"):
        raise ValueError("No fault transaction for the target")
    identifier = entry["transaction"]
    if len(identifier) != 32 or any(c not in "0123456789abcdef" for c in identifier):
        raise ValueError("Invalid recovery transaction")
    if not sys.stdin.isatty():
        raise ValueError("Recovery needs explicit interactive operator confirmation")
    token = "RECOVER " + identifier[:12]
    print("Phục hồi khẩn cấp đúng transaction:", identifier, "trên", target)
    if input("Gõ " + token + ": ").strip() != token:
        raise ValueError("Recovery cancelled")
    # Recovery uses the node's existing private journal, not current policy or
    # a regenerated plan. Node fencing still refuses unrelated changes.
    transport, nodes, _ = transport_for(
        plan["source_run"],
        credentials_file,
        become=become,
        ssh_config=ssh_config,
        check_source=False,
        check_policy=False,
    )
    value = transport.request(
        target,
        operation=(
            "recover-cql-fault" if plan.get("engine") == "cql_fault" else "recover"
        ),
        transaction=identifier,
        operator_confirmed=True,
        peer_ips=[n["ansible_host"] for n in nodes.values()],
    )
    write_json(
        out,
        {
            "schema_version": "2.0",
            "recovery": True,
            "operator": getpass.getuser(),
            "target": target,
            "transaction": identifier,
            "result": value,
        },
    )
    return value


# Đọc trạng thái giao dịch đã lọc bí mật từ các node.
def status(plan_path, receipt_path, *, credentials_file, become=False, ssh_config=None):
    plan = validate_document(json.loads(Path(plan_path).read_text()), "plan-v2")
    receipt = json.loads(Path(receipt_path).read_text())
    if (
        receipt["plan_sha256"] != digest(plan_path)
        or plan.get("engine") not in {"general", "cql_fault"}
        or plan["test_only"]
    ):
        raise ValueError("A matching live remediation or CQL-fault receipt is required")
    transport, _, _ = transport_for(
        plan["source_run"],
        credentials_file,
        become=become,
        ssh_config=ssh_config,
        check_source=False,
        check_policy=False,
    )
    result = {}
    for target, entries in receipt["nodes"].items():
        if isinstance(entries, list):
            entries = entries
        else:
            entries = [entries]
        result[target] = [
            transport.request(
                target,
                operation=(
                    "status-cql-fault"
                    if plan.get("engine") == "cql_fault"
                    else "status-general"
                ),
                transaction=entry["transaction"],
            )
            for entry in entries
        ]
    return result
