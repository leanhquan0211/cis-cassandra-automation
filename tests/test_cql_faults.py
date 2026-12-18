"""Stateful CQL model plus real private journals, no SSH or database mutation."""

from contextlib import contextmanager, nullcontext
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
import re
from types import SimpleNamespace

import pytest

from test_controls_v2 import cases, fixture_run
from cis_lab import fault_cql as fault
from cis_lab import node_mutations as logging_fault
from cis_lab import remediation_runtime as runtime
from cis_lab import remediation_cql as cql
from cis_lab.planning import build_plan
from cis_lab.registry import CONTROLS


@pytest.fixture
# Tạo cụm CQL trong bộ nhớ, mọi file giao dịch chỉ nằm trong tmp_path.
def model(tmp_path, cases, monkeypatch):
    policy, data = cases
    baseline = deepcopy(data["3.3"])
    state = {"roles": baseline, "queries": [], "failure": None, "watchdog": []}
    peers = ["192.0.2.1", "192.0.2.2", "192.0.2.3"]
    ctx = SimpleNamespace(
        request={
            "credentials": {"username": "lab_dba", "password": "SYNTHETIC TEST ONLY"},
            "peer_ips": peers,
        },
        variables={"ansible_host": peers[0]},
        cache={},
        config=lambda: {
            "authenticator": "PasswordAuthenticator",
            "authorizer": "CassandraAuthorizer",
        },
    )

    class Client:
        # Giữ endpoint tổng hợp để phép kiểm hội tụ thật sự duyệt đủ ba máy.
        def __init__(self, host):
            self.host = host

        # Chỉ nhận CREATE NOLOGIN và DROP role trong namespace fault.
        def execute(self, query, timeout=15):
            state["queries"].append(query)
            match = re.fullmatch(
                r'CREATE ROLE "(cis_fault_[0-9a-f]{32}_(?:31|33))" WITH LOGIN = false AND SUPERUSER = (true|false)',
                query,
            )
            if match:
                assert not any(r["role"] == match[1] for r in state["roles"]["roles"])
                state["roles"]["roles"].append(
                    {
                        "role": match[1],
                        "can_login": False,
                        "is_superuser": match[2] == "true",
                        "member_of": [],
                    }
                )
                state["roles"]["roles"].sort(key=lambda r: r["role"])
                if state["failure"] == "after_create":
                    raise TimeoutError("SYNTHETIC UNKNOWN CREATE OUTCOME")
                return []
            match = re.fullmatch(
                r'DROP ROLE "(cis_fault_[0-9a-f]{32}_(?:31|33))"', query
            )
            assert match, query
            if state["failure"] == "drop_failed":
                raise TimeoutError("SYNTHETIC RECOVERY CONNECTION FAILURE")
            state["roles"]["roles"] = [
                r for r in state["roles"]["roles"] if r["role"] != match[1]
            ]
            return []

    @contextmanager
    # Không mở kết nối, chỉ đưa client của mô hình vào cùng code backend.
    def session(context, login=None, host=None):
        yield Client(host or peers[0])

    # Trả dữ liệu khác host ID nhưng cùng role state như các endpoint thật.
    def snapshot(context):
        return deepcopy(state["roles"])

    # Đọc role của endpoint mô hình để kiểm đường wait_cluster.
    def read_roles(client, request):
        value = deepcopy(state["roles"])
        value["host_id"] = "h" + str(peers.index(client.host) + 1)
        return value

    # Giữ metadata node cố định, chỉ role thử được thay đổi trong mô hình.
    def inspect_node(context):
        return {
            "role_state": snapshot(context),
            "protected": {"linux": {"labadmin": "UNCHANGED"}, "files": {}, "roles": {}},
            "machine_id": "SYNTHETIC",
            "config_sha256": "CONFIG",
            "logback_sha256": "LOG",
            "logback_path": "/etc/cassandra/logback.xml",
            "runtime_levels": {"ROOT": "INFO"},
            "service": "UNCHANGED",
        }

    # Ghi nhận rằng watchdog được thiết lập trước câu CREATE đầu tiên.
    def watchdog(folder, context, **options):
        journal = json.loads((folder / "state.json").read_text())
        assert not state["queries"] and journal["phase"] == "PREPARED"
        state["watchdog"].append(options)

    monkeypatch.setattr(fault, "BASE", tmp_path / "cql-transactions")
    monkeypatch.setattr(logging_fault, "BASE", tmp_path / "logging-transactions")
    monkeypatch.setattr(logging_fault, "healthy", lambda context: None)
    monkeypatch.setattr(logging_fault, "watchdog", watchdog)
    monkeypatch.setattr(cql, "session", session)
    monkeypatch.setattr(cql, "snapshot", snapshot)
    monkeypatch.setattr(cql, "verify_login", lambda *args, **kwargs: None)
    monkeypatch.setattr(cql.probe, "read_roles", read_roles)
    monkeypatch.setattr(runtime, "inspect", inspect_node)
    return SimpleNamespace(ctx=ctx, state=state, policy=policy, baseline=baseline)


# Chuẩn bị request có nhãn chữ ký tổng hợp, chỉ gọi backend đã mock mọi CQL.
def request(model, controls=("3.1", "3.3")):
    plan_id = "a" * 32
    actions = []
    for cid in controls:
        module = CONTROLS[cid].implementation("fault")
        parameters = module.plan({**model.baseline, "_fault_id": plan_id}, model.policy)
        actions.append({"control_id": cid, "parameters": parameters})
    return {
        "kind": "fault",
        "transaction": "b" * 32,
        "plan_id": plan_id,
        "signed_approval_verified": True,
        "approval_expires_at_utc": (
            datetime.now(timezone.utc) + timedelta(minutes=5)
        ).isoformat(),
        "ttl": 180,
        "expected": fault.inspect(model.ctx),
        "actions": actions,
        "policy": model.policy,
    }


# Hai fault CQL chỉ tạo đúng role thử và không thay role có sẵn.
def test_fault_both_controls_keeps_members_and_produces_real_findings(model):
    result = fault.perform(request(model), model.ctx)
    assert result["fault"] and not result["restart"]
    assert len(result["roles"]) == 2 and len(model.state["watchdog"]) == 1
    for cid in ("3.1", "3.3"):
        assert (
            CONTROLS[cid]
            .implementation()
            .evaluate(model.state["roles"], model.policy)
            .status
            == "FAIL"
        )
    original = {r["role"]: r for r in model.baseline["roles"]}
    after = {r["role"]: r for r in model.state["roles"]["roles"]}
    assert all(after[name] == value for name, value in original.items())
    assert all(
        after[name]["can_login"] is False and after[name]["member_of"] == []
        for name in result["roles"]
    )
    assert model.state["roles"]["permissions"] == model.baseline["permissions"]
    assert all("PASSWORD" not in q and "GRANT" not in q for q in model.state["queries"])


# Remediation 3.3 dùng code CQL hiện hành để dọn riêng các role thử đã tạo.
def test_fault_then_actual_remediation_backend_closes_its_journal(model):
    fault.perform(request(model), model.ctx)
    parameters = (
        CONTROLS["3.3"]
        .implementation("remediation")
        .plan(model.state["roles"], model.policy)
    )
    current = runtime.inspect(model.ctx)
    fault.allow_remediation(model.ctx, current, [{"control_id": "3.3"}])
    tx = SimpleNamespace(
        ctx=model.ctx,
        inputs={},
        next_credentials=None,
        record=lambda *args, **kwargs: None,
    )
    cql.execute(tx, parameters)
    fault.reconcile(model.ctx)
    assert fault.role_view(model.state["roles"]) == fault.role_view(model.baseline)
    _, state = fault.journal("b" * 32)
    assert state["phase"] == "REMEDIATED"
    assert not (fault.BASE / "active.json").exists()
    for cid in ("3.1", "3.3", "3.7", "3.8"):
        assert (
            CONTROLS[cid]
            .implementation()
            .evaluate(model.state["roles"], model.policy)
            .status
            == "PASS"
        )


# Recovery xóa đúng role thuộc giao dịch thay vì sửa kết quả JSON.
def test_recovery_only_drops_owned_roles(model):
    fault.perform(request(model), model.ctx)
    folder, state = fault.journal("b" * 32)
    assert fault.restore(folder, state, model.ctx)["recovered"]
    assert fault.role_view(model.state["roles"]) == fault.role_view(model.baseline)


@pytest.mark.parametrize(
    "change", ["existing_role", "grant_to_user", "enable_login", "new_permission"]
)
# Thay đổi ngoài plan hoặc cấp role thử cho user khác luôn chặn recovery.
def test_recovery_refuses_unrelated_changes(model, change):
    result = fault.perform(request(model), model.ctx)
    name = result["roles"][0]
    if change == "existing_role":
        model.state["roles"]["roles"][0]["can_login"] = not model.state["roles"][
            "roles"
        ][0]["can_login"]
    elif change == "grant_to_user":
        model.state["roles"]["roles"][0]["member_of"].append(name)
    elif change == "enable_login":
        next(r for r in model.state["roles"]["roles"] if r["role"] == name)[
            "can_login"
        ] = True
    else:
        model.state["roles"]["permissions"].append(
            {"role": name, "resource": "data/all", "permission": "SELECT"}
        )
    before = deepcopy(model.state["roles"])
    folder, state = fault.journal("b" * 32)
    with pytest.raises(ValueError):
        fault.restore(folder, state, model.ctx)
    assert model.state["roles"] == before


# CREATE timeout không được coi role đã tạo chắc chắn hoặc tự xóa role chưa rõ.
def test_uncertain_create_needs_explicit_recovery(model):
    model.state["failure"] = "after_create"
    with pytest.raises(RuntimeError, match="INSPECT_STATUS"):
        fault.perform(request(model, ("3.3",)), model.ctx)
    folder, state = fault.journal("b" * 32)
    assert state["phase"] == "RECOVERY_REQUIRED" and state["pending_role"]
    assert not any(q.startswith("DROP") for q in model.state["queries"])
    with pytest.raises(ValueError, match="uncertain"):
        fault.restore(folder, state, model.ctx)
    assert fault.restore(folder, state, model.ctx, allow_pending=True)["recovered"]


# Phục hồi đứt kết nối phải lưu RECOVERY_REQUIRED và cho phép thử lại có kiểm soát.
def test_interrupted_recovery_does_not_claim_completion(model, monkeypatch):
    fault.perform(request(model, ("3.3",)), model.ctx)
    monkeypatch.setattr(logging_fault, "locked", nullcontext)
    packet = {
        "operation": "recover-cql-fault",
        "transaction": "b" * 32,
        "operator_confirmed": True,
    }
    model.state["failure"] = "drop_failed"
    with pytest.raises(TimeoutError):
        fault.dispatch(packet, model.ctx)
    _, state = fault.journal("b" * 32)
    assert state["phase"] == "RECOVERY_REQUIRED"
    assert (fault.BASE / "active.json").exists()
    model.state["failure"] = None
    assert fault.dispatch(packet, model.ctx)["recovered"]


# Thiếu chữ ký phải bị từ chối trước bất kỳ câu lệnh ghi nào.
def test_unsigned_fault_is_refused(model):
    value = request(model)
    value["signed_approval_verified"] = False
    with pytest.raises(ValueError, match="signed approval"):
        fault.perform(value, model.ctx)
    assert not model.state["queries"] and not fault.BASE.exists()


# Tham số bật LOGIN hoặc nhắm role có sẵn không thể lọt vào backend.
def test_tampered_parameters_are_refused_before_create(model):
    value = request(model)
    value["actions"][0]["parameters"]["role"] = "lab_dba"
    with pytest.raises(ValueError, match="differ"):
        fault.perform(value, model.ctx)
    assert not model.state["queries"]


# CQL fault không chạy chồng lên giao dịch logging còn hiệu lực.
def test_active_logging_fault_blocks_cql_fault(model):
    logging_fault.BASE.mkdir()
    (logging_fault.BASE / "active.json").write_text("{}")
    with pytest.raises(ValueError, match="active fault"):
        fault.perform(request(model), model.ctx)
    assert not model.state["queries"]


# Plan tạo hai action cấp cụm qua một node điều phối, không lặp ba lần.
def test_planner_uses_single_coordinator_for_both_controls(
    tmp_path, cases, monkeypatch
):
    _, out, _ = fixture_run(tmp_path, cases, monkeypatch)
    plan = build_plan(out, tmp_path / "fault.json", kind="fault", controls="3.1,3.3")
    assert plan["engine"] == "cql_fault" and not plan["blocked"]
    assert len(plan["actions"]) == 2
    assert {a["target"] for a in plan["actions"]} == {"cass-dev1"}
    assert all(a["signed_approval_required"] for a in plan["actions"])


@pytest.mark.parametrize("option", ["partial", "wrong_coordinator", "mixed"])
# Chặn thiếu node, sai node điều phối và trộn fault CQL với logging.
def test_planner_blocks_unsafe_cql_stages(tmp_path, cases, monkeypatch, option):
    _, out, _ = fixture_run(
        tmp_path, cases, monkeypatch, limit="cass-dev1" if option == "partial" else None
    )
    plan = build_plan(
        out,
        tmp_path / "fault.json",
        kind="fault",
        controls="3.1,4.1" if option == "mixed" else "3.1",
        targets="cass-dev2" if option == "wrong_coordinator" else None,
    )
    assert plan["blocked"]


# Role-plan luôn gắn đúng ID plan và backend 3.7/3.8 vẫn không được bật.
def test_no_other_fault_controls_are_enabled(cases):
    policy, data = cases
    for cid in ("3.1", "3.3"):
        with pytest.raises(ValueError, match="identifier"):
            CONTROLS[cid].implementation("fault").plan(data[cid], policy)
    for cid in ("3.7", "3.8", "1.6", "3.6"):
        assert CONTROLS[cid].implementation("fault").CAPABILITY["supported"] is False
