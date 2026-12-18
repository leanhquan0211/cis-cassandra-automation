"""Synthetic admission/transport only, exercising the CQL fault CLI pipeline."""

from copy import deepcopy
import json
from types import SimpleNamespace

import pytest

from test_controls_v2 import cases, fixture_run
from cis_lab import executor, planning, provenance
from cis_lab.inputs import nodes_from_inventory


# Thay toàn bộ mạng và admission bằng mô hình, không thể gửi yêu cầu SSH thật.
def prepared_plan(tmp_path, cases, monkeypatch):
    policy, _ = cases

    # Bổ sung metadata tổng hợp để kiểm các guard lập plan live.
    def metadata(nodes):
        for name, node in nodes.items():
            node["metadata"].update(
                config_sha256="SYNTHETIC-CONFIG-" + name,
                logback_sha256="SYNTHETIC-LOG-" + name,
                logback_path="/etc/cassandra/logback.xml",
                runtime_levels={"ROOT": "INFO"},
            )

    _, out, _ = fixture_run(tmp_path, cases, monkeypatch, mutate=metadata)
    meta_path = out / "run.json"
    meta = json.loads(meta_path.read_text())
    meta["source_mode"] = "ssh"
    meta_path.write_text(json.dumps(meta))
    _, nodes, _ = nodes_from_inventory(meta["inventory"])

    class Transport:
        # Chỉ giữ dữ liệu mô hình, không có thư viện mạng trong transport này.
        def __init__(self):
            self.credentials = {"username": "lab_dba", "password": "SYNTHETIC ONLY"}
            self.calls = []
            self.writes = []
            self.states = {}
            for name in nodes:
                role_state = json.loads(
                    (out / "evidence" / (name + "-3.1.json")).read_text()
                )["data"]
                self.states[name] = {
                    **meta["node_metadata"][name],
                    "role_state": role_state,
                    "active_logging_fault": False,
                    "active_cql_fault": None,
                }

        # Kiểm đúng RPC và tham số thay vì thực thi CQL.
        def request(self, target, operation, **fields):
            self.calls.append((target, operation, fields))
            if operation == "inspect-cql-fault":
                return deepcopy(self.states[target])
            if operation == "execute-cql-fault":
                assert fields["signed_approval_verified"] is True
                assert fields["kind"] == "fault"
                assert len(fields["peer_ips"]) == 3
                self.writes.append((target, fields))
                return {
                    "fault": True,
                    "transaction": fields["transaction"],
                    "phase": "SYNTHETIC",
                    "changed": True,
                }
            if operation == "status-cql-fault":
                return {
                    "phase": "RECOVERY_REQUIRED",
                    "transaction": fields["transaction"],
                }
            assert operation == "recover-cql-fault"
            assert fields["operator_confirmed"] is True
            return {"recovered": True}

    transport = Transport()
    monkeypatch.setattr(provenance, "verify", lambda *args: None)
    monkeypatch.setattr(
        planning, "transport_for", lambda *args, **kwargs: (transport, nodes, policy)
    )
    monkeypatch.setattr(
        executor, "transport_for", lambda *args, **kwargs: (transport, nodes, policy)
    )
    plan_path = tmp_path / "fault-plan.json"
    plan = planning.build_plan(out, plan_path, kind="fault", controls="3.1,3.3")
    # Đây là xác nhận của unit test, không phải receipt phê duyệt dùng cho VM.
    monkeypatch.setattr(
        executor,
        "authorize",
        lambda *args, **kwargs: (
            {
                "approved_by": "SYNTHETIC UNIT TEST",
                "expires_at_utc": plan["expires_at_utc"],
            },
            True,
        ),
    )
    transport.calls.clear()
    return SimpleNamespace(path=plan_path, plan=plan, transport=transport, out=out)


# Planner kiểm cả ba peer nhưng executor chỉ gửi đúng một lần ghi cấp cụm.
def test_live_shape_plan_and_executor_use_one_coordinator(tmp_path, cases, monkeypatch):
    value = prepared_plan(tmp_path, cases, monkeypatch)
    assert len(value.plan["peer_expected"]) == 3
    assert set(value.plan["expected"]) == {"cass-dev1"}
    receipt = executor.apply(
        value.path, out=tmp_path / "receipt.json", credentials_file=None
    )
    assert receipt["complete"]
    assert len(value.transport.writes) == 1
    target, fields = value.transport.writes[0]
    assert target == "cass-dev1"
    assert {action["control_id"] for action in fields["actions"]} == {"3.1", "3.3"}
    assert all(
        action["parameters"]["can_login"] is False for action in fields["actions"]
    )


@pytest.mark.parametrize(
    "change", ["peer_drift", "peer_logging_fault", "engine", "signature", "parameters"]
)
# Từ chối trước ghi khi peer, engine, yêu cầu chữ ký hoặc tham số không còn đúng.
def test_cql_fault_executor_refuses_tampering(tmp_path, cases, monkeypatch, change):
    value = prepared_plan(tmp_path, cases, monkeypatch)
    if change == "peer_drift":
        value.transport.states["cass-dev2"]["config_sha256"] = "CHANGED"
    elif change == "peer_logging_fault":
        value.transport.states["cass-dev2"]["active_logging_fault"] = True
    elif change == "engine":
        value.plan["engine"] = "logging"
    elif change == "signature":
        value.plan["actions"][0]["signed_approval_required"] = False
    else:
        value.plan["actions"][0]["parameters"]["can_login"] = True
    value.path.write_text(json.dumps(value.plan))
    with pytest.raises(ValueError):
        executor.apply(value.path, out=tmp_path / "receipt.json", credentials_file=None)
    assert not value.transport.writes


# Receipt PENDING vẫn có thể đọc status và phục hồi giao dịch có kết quả chưa rõ.
def test_status_and_recover_route_partial_cql_receipts(tmp_path, cases, monkeypatch):
    value = prepared_plan(tmp_path, cases, monkeypatch)
    from cis_lab.inputs import digest

    transaction = "c" * 32
    receipt_path = tmp_path / "partial.json"
    receipt_path.write_text(
        json.dumps(
            {
                "plan_sha256": digest(value.path),
                "nodes": {
                    "cass-dev1": {
                        "transaction": transaction,
                        "state": "PENDING",
                        "fault": True,
                    }
                },
            }
        )
    )
    status = executor.status(value.path, receipt_path, credentials_file=None)
    assert status["cass-dev1"][0]["phase"] == "RECOVERY_REQUIRED"
    monkeypatch.setattr(executor.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt: "RECOVER " + transaction[:12])
    result = executor.recover(
        value.path,
        receipt_path,
        "cass-dev1",
        out=tmp_path / "recovery.json",
        credentials_file=None,
    )
    assert result["recovered"]
