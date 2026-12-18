"""Disposable NOLOGIN roles for faults 3.1/3.3, with bounded private recovery."""

from copy import deepcopy
from datetime import datetime, timezone
import importlib
import json
from pathlib import Path
import re
import time

from cis_lab.control_utils import approved, approved_roles, roles
from cis_lab.remediation_support import require, PROTECTED_ROLES
from cis_lab import remediation_cql as cql

BASE = Path("/var/lib/cis-lab/cql-fault-transactions")
CONTROLS = frozenset({"3.1", "3.3"})
ROLE_PATTERN = re.compile(r"cis_fault_([0-9a-f]{32})_(31|33)")
ACTIVE_PHASES = ("PREPARED", "APPLYING", "FAULTED", "RECOVERING", "RECOVERY_REQUIRED")


# Nhận diện đúng namespace role thử, không nhận tên role tùy ý.
def is_fault_role(name):
    return isinstance(name, str) and ROLE_PATTERN.fullmatch(name) is not None


# Tìm role fault còn tồn tại, kể cả khi marker cục bộ đã bị mất.
def has_fault_roles(observation):
    return any(
        is_fault_role(record.get("role")) for record in observation.get("roles", [])
    )


# Chọn tên từ ID plan, không sửa role có sẵn hoặc role đã được duyệt.
def role_plan(observation, policy, control_id):
    require(control_id in CONTROLS, "Unsupported CQL fault control")
    require(approved(policy), "CQL fault needs a reviewed current policy")
    expected = approved_roles(policy)
    require(expected is not None, "Review the approved role inventory first")
    observed = roles(observation)
    require(
        not has_fault_roles(observation),
        "Resolve existing disposable fault roles first",
    )
    plan_id = observation.get("_fault_id", "")
    require(
        re.fullmatch(r"[0-9a-f]{32}", plan_id), "Missing bound fault plan identifier"
    )
    name = "cis_fault_" + plan_id + "_" + control_id.replace(".", "")
    require(
        name not in observed and name not in expected,
        "Disposable role already exists or is approved",
    )
    return {
        "role": name,
        "can_login": False,
        "is_superuser": control_id == "3.1",
        "member_of": [],
    }


# Kiểm tham số trước khi tạo CQL, không nhận password, grant hoặc câu lệnh thô.
def prepare_role(parameters, control_id):
    require(
        set(parameters) == {"role", "can_login", "is_superuser", "member_of"},
        "Invalid disposable role parameters",
    )
    match = ROLE_PATTERN.fullmatch(parameters.get("role", ""))
    require(
        match is not None and match[2] == control_id.replace(".", ""),
        "Role is outside its fault namespace",
    )
    require(
        parameters["can_login"] is False and parameters["member_of"] == [],
        "Fault roles must not log in or inherit roles",
    )
    require(
        parameters["is_superuser"] is (control_id == "3.1"),
        "Unexpected fault superuser flag",
    )
    require(
        parameters["role"] not in PROTECTED_ROLES, "Protected role cannot be targeted"
    )
    return deepcopy(parameters)


# Chuẩn hóa dữ liệu cấp cụm để so giữa các endpoint có host ID khác nhau.
def role_view(observation):
    by_name = roles(observation)
    return {
        "roles": sorted(by_name.values(), key=lambda item: item["role"]),
        "permissions": sorted(
            observation["permissions"],
            key=lambda item: (item["role"], item["resource"], item["permission"]),
        ),
        "cluster_name": observation["cluster_name"],
    }


# Đọc node cùng marker giao dịch, không thay đổi cấu hình hoặc database.
def inspect(ctx):
    from cis_lab import remediation_runtime as runtime
    from cis_lab import node_mutations as logging_faults

    result = runtime.inspect(ctx)
    result["active_logging_fault"] = (logging_faults.BASE / "active.json").exists()
    active = BASE / "active.json"
    result["active_cql_fault"] = (
        json.loads(active.read_text())["id"] if active.exists() else None
    )
    return result


# Lưu journal riêng tư, tuyệt đối không ghi credential hoặc private key.
def save(folder, state):
    from cis_lab.node_mutations import write_state

    write_state(folder, state)


# Nạp journal theo ID và xác minh tên role thuộc đúng plan đã lưu.
def journal(identifier):
    require(
        isinstance(identifier, str) and re.fullmatch(r"[0-9a-f]{32}", identifier),
        "Invalid CQL fault transaction",
    )
    folder = BASE / identifier
    require(not folder.is_symlink(), "Symlink journal refused")
    state = json.loads((folder / "state.json").read_text())
    require(
        state.get("id") == identifier
        and state.get("kind") == "cql_fault"
        and state.get("schema_version") == "2.0",
        "Invalid CQL fault journal",
    )
    for name, expected in state["owned_roles"].items():
        match = ROLE_PATTERN.fullmatch(name)
        require(
            match is not None and match[1] == state["plan_id"],
            "Journal role is outside its plan namespace",
        )
        control_id = {"31": "3.1", "33": "3.3"}[match[2]]
        require(
            prepare_role(expected, control_id)["role"] == name, "Invalid journal role"
        )
    return folder, state


# Giữ mọi role/quyền cũ và từ chối role thử bị cấp LOGIN/membership bất ngờ.
def validate_role_changes(state, observation, *, allow_missing=False):
    actual = roles(observation)
    original = roles(state["before_roles"])
    owned = state["owned_roles"]
    require(
        observation["cluster_name"] == state["before_roles"]["cluster_name"],
        "Cluster changed during CQL fault",
    )
    require(
        set(actual) - set(owned) == set(original),
        "Unrelated roles changed during CQL fault",
    )
    for name, record in original.items():
        require(
            actual.get(name) == record,
            "Existing role attributes or memberships changed",
        )
    require(
        observation["permissions"] == state["before_roles"]["permissions"],
        "Permission inventory changed during CQL fault",
    )
    for name, expected in owned.items():
        if name not in actual:
            require(allow_missing, "Disposable fault role is missing")
            continue
        value = actual[name]
        require(
            value["can_login"] is False and value["member_of"] == [],
            "Disposable role gained login or membership",
        )
        require(
            value["is_superuser"] is False
            or value["is_superuser"] == expected["is_superuser"],
            "Disposable role gained unexpected privilege",
        )
        require(
            all(name not in other["member_of"] for other in actual.values()),
            "Disposable fault role was granted to another role",
        )


# Đợi role state hội tụ ở mọi endpoint, không tự retry câu lệnh ghi CQL.
def wait_cluster(ctx, expected, timeout=45):
    hosts = ctx.request.get("peer_ips") or [ctx.variables["ansible_host"]]
    deadline = time.monotonic() + timeout
    while True:
        try:
            identities = set()
            for host in hosts:
                with cql.session(ctx, host=host) as client:
                    data = cql.probe.read_roles(
                        client, {**ctx.request["credentials"], "host": host}
                    )
                require(data["host_id"] not in identities, "Duplicate CQL endpoint")
                identities.add(data["host_id"])
                require(
                    role_view(data) == role_view(expected),
                    "CQL role changes have not converged",
                )
            return
        except Exception:
            if time.monotonic() >= deadline:
                raise RuntimeError("CQL_FAULT_ENDPOINT_VERIFICATION_FAILED") from None
            time.sleep(2)


# Giữ SSH/sudo/TLS, cấu hình và tiến trình ngoài phạm vi fault.
def preserved(state, current):
    from cis_lab.remediation_runtime import assert_preserved

    assert_preserved(state["before"]["protected"], current["protected"])
    for field in (
        "machine_id",
        "config_sha256",
        "logback_sha256",
        "runtime_levels",
        "service",
    ):
        require(
            current.get(field) == state["before"].get(field),
            "Unrelated node state changed during CQL fault",
        )


# Chỉ gỡ marker nếu nó vẫn chỉ tới đúng giao dịch đang xử lý.
def clear_active(identifier):
    active = BASE / "active.json"
    if active.exists():
        require(
            json.loads(active.read_text())["id"] == identifier,
            "Another CQL fault transaction is active",
        )
        active.unlink()


# Xóa riêng role thử đã xác nhận, từ chối đoán ownership khi CREATE timeout.
def restore(folder, state, ctx, *, allow_pending=False):
    current = inspect(ctx)
    preserved(state, current)
    validate_role_changes(state, current["role_state"], allow_missing=True)
    if state.get("pending_role"):
        require(
            allow_pending,
            "Creation outcome uncertain; explicit operator recovery required",
        )
    state["phase"] = "RECOVERING"
    save(folder, state)
    observed = roles(current["role_state"])
    for name in state["owned_roles"]:
        if name not in observed:
            continue
        require(
            name in state["created_roles"]
            or (allow_pending and name == state.get("pending_role")),
            "Role ownership was not confirmed",
        )
        state["pending_drop"] = name
        save(folder, state)
        with cql.session(ctx) as client:
            client.execute("DROP ROLE " + cql.quoted(name), timeout=15)
        state["pending_drop"] = None
        save(folder, state)
    wait_cluster(ctx, state["before_roles"])
    after = inspect(ctx)
    preserved(state, after)
    require(
        role_view(after["role_state"]) == role_view(state["before_roles"]),
        "CQL fault recovery was not verified",
    )
    state["pending_role"] = None
    state["phase"] = "RECOVERED"
    save(folder, state)
    clear_active(state["id"])
    return {
        "recovered": True,
        "method": "Disposable-role recovery from private journal",
        "transaction": state["id"],
    }


# Watchdog không được tự nhận ownership của câu CREATE có kết quả chưa rõ.
def recover_watchdog(folder, state, ctx):
    return restore(folder, state, ctx)


# Tạo role thử sau kiểm chữ ký và bật watchdog trước câu ghi đầu tiên.
def perform(request, ctx):
    from cis_lab import node_mutations as logging_faults

    require(
        request.get("kind") == "fault"
        and request.get("signed_approval_verified") is True,
        "CQL fault requires a trusted signed approval",
    )
    expires = datetime.fromisoformat(
        request["approval_expires_at_utc"].replace("Z", "+00:00")
    )
    require(datetime.now(timezone.utc) < expires, "CQL fault approval expired")
    require(180 <= request["ttl"] <= 900, "Invalid CQL fault TTL")
    current = inspect(ctx)
    require(current == request["expected"], "Node drifted before CQL fault")
    require(
        not current["active_logging_fault"] and not current["active_cql_fault"],
        "Finish active fault transactions first",
    )
    require(
        not has_fault_roles(current["role_state"]),
        "Resolve existing disposable fault roles first",
    )
    logging_faults.healthy(ctx)
    ctx.request["expected_cluster"] = current["role_state"]["cluster_name"]
    cql.verify_login(ctx, ctx.request["credentials"])
    plan_id = request["plan_id"]
    require(re.fullmatch(r"[0-9a-f]{32}", plan_id), "Invalid CQL fault plan ID")
    owned = {}
    selected = []
    for action in request["actions"]:
        cid = action["control_id"]
        require(
            cid in CONTROLS and cid not in selected,
            "Unsupported or duplicate CQL fault action",
        )
        module = importlib.import_module(
            "controls.cis_" + cid.replace(".", "_") + ".fault"
        )
        expected = module.plan(
            {**current["role_state"], "_fault_id": plan_id}, request["policy"]
        )
        require(
            action["parameters"] == expected, "CQL fault parameters differ from plan"
        )
        value = module.prepare(ctx, expected)
        owned[value["role"]] = value
        selected.append(cid)
    require(owned, "Empty CQL fault")
    identifier = request["transaction"]
    require(re.fullmatch(r"[0-9a-f]{32}", identifier), "Invalid CQL transaction ID")
    BASE.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not BASE.is_symlink(), "Symlink journal root refused")
    BASE.chmod(0o700)
    folder = BASE / identifier
    folder.mkdir(mode=0o700)
    state = {
        "schema_version": "2.0",
        "kind": "cql_fault",
        "id": identifier,
        "plan_id": plan_id,
        "phase": "PREPARED",
        "controls": selected,
        "before": current,
        "before_roles": current["role_state"],
        "owned_roles": owned,
        "created_roles": [],
        "pending_role": None,
        "expires_epoch": time.time() + request["ttl"],
    }
    save(folder, state)
    logging_faults.atomic(BASE / "active.json", json.dumps({"id": identifier}).encode())
    logging_faults.watchdog(
        folder, ctx, recover_callback=recover_watchdog, active_phases=ACTIVE_PHASES
    )
    try:
        for name, expected in owned.items():
            require(
                datetime.now(timezone.utc) < expires,
                "Approval expired before CQL write",
            )
            state["phase"] = "APPLYING"
            state["pending_role"] = name
            save(folder, state)
            superuser = "true" if expected["is_superuser"] else "false"
            statement = (
                "CREATE ROLE "
                + cql.quoted(name)
                + " WITH LOGIN = false AND SUPERUSER = "
                + superuser
            )
            with cql.session(ctx) as client:
                client.execute(statement, timeout=15)
            state["created_roles"].append(name)
            state["pending_role"] = None
            save(folder, state)
        expected_roles = deepcopy(state["before_roles"])
        expected_roles["roles"].extend(deepcopy(list(owned.values())))
        expected_roles["roles"].sort(key=lambda record: record["role"])
        wait_cluster(ctx, expected_roles)
        after = inspect(ctx)
        preserved(state, after)
        validate_role_changes(state, after["role_state"])
        for name, expected in owned.items():
            require(
                roles(after["role_state"])[name] == expected,
                "Fault role attributes were not verified",
            )
        wait_cluster(ctx, after["role_state"])
        for cid in selected:
            audit = importlib.import_module(
                "controls.cis_" + cid.replace(".", "_") + ".audit"
            )
            require(
                audit.evaluate(after["role_state"], request["policy"]).status == "FAIL",
                "CQL fault did not produce intended finding",
            )
        state["phase"] = "FAULTED"
        save(folder, state)
        return {
            "changed": True,
            "fault": True,
            "transaction": identifier,
            "controls": selected,
            "roles": list(owned),
            "restart": False,
            "protected_access_preserved": True,
            "phase": "FAULTED",
        }
    except BaseException as error:
        state["phase"] = "RECOVERY_REQUIRED"
        state["failure_type"] = type(error).__name__
        save(folder, state)
        try:
            restore(folder, state, ctx)
        except BaseException:
            state["phase"] = "RECOVERY_REQUIRED"
            save(folder, state)
        raise RuntimeError("CQL_FAULT_FAILED_INSPECT_STATUS") from None


# Chỉ cho sửa 3.1/3.3 tại node điều phối trong lúc role fault còn tồn tại.
def allow_remediation(ctx, current, actions):
    active = BASE / "active.json"
    if not has_fault_roles(current["role_state"]) and not active.exists():
        return
    require(
        {a["control_id"] for a in actions} <= CONTROLS,
        "Finish the CQL fault before other remediation",
    )
    require(active.exists(), "Use the original CQL fault coordinator for remediation")
    _, state = journal(json.loads(active.read_text())["id"])
    preserved(state, current)
    validate_role_changes(state, current["role_state"], allow_missing=True)
    require(
        not state.get("pending_role"), "Resolve uncertain CREATE before remediation"
    )


# Đóng fault khi remediation đã dọn các role thử, không phục hồi từ backup.
def reconcile(ctx):
    active = BASE / "active.json"
    if not active.exists():
        return
    folder, state = journal(json.loads(active.read_text())["id"])
    current = inspect(ctx)
    preserved(state, current)
    validate_role_changes(state, current["role_state"], allow_missing=True)
    if not set(state["owned_roles"]) & set(roles(current["role_state"])):
        wait_cluster(ctx, state["before_roles"])
        state["phase"] = "REMEDIATED"
        save(folder, state)
        clear_active(state["id"])


# Điều phối inspect/apply/status/recover với khóa thay đổi chung trên node.
def dispatch(request, ctx):
    from cis_lab.node_mutations import locked

    with locked():
        operation = request["operation"]
        if operation == "inspect-cql-fault":
            return inspect(ctx)
        if operation == "execute-cql-fault":
            return perform(request, ctx)
        folder, state = journal(request["transaction"])
        if operation == "status-cql-fault":
            return {
                "transaction": state["id"],
                "phase": state["phase"],
                "controls": state["controls"],
                "roles": list(state["owned_roles"]),
                "created_roles": state["created_roles"],
                "pending_role": state.get("pending_role"),
                "expires_epoch": state["expires_epoch"],
            }
        if operation == "recover-cql-fault":
            try:
                return restore(
                    folder,
                    state,
                    ctx,
                    allow_pending=request.get("operator_confirmed") is True,
                )
            except BaseException as error:
                state["phase"] = "RECOVERY_REQUIRED"
                state["failure_type"] = type(error).__name__
                save(folder, state)
                raise
        raise ValueError("Unknown CQL fault operation")
