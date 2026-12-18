"""Synthetic transport only: verify orchestration never bypasses the plan contract."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
import pytest
from test_controls_v2 import cases, fixture_run
from test_remediation import private_document
from cis_lab.planning import build_plan
from cis_lab import executor, provenance


def synthetic_plan(tmp_path, cases, monkeypatch, cid, private=None):
    def mutate(nodes):
        for node in nodes.values():
            if cid == "5.1":
                node["observations"][cid]["data"]["internode_encryption"] = "none"
            else:
                node["observations"][cid]["data"][
                    "authenticator"
                ] = "AllowAllAuthenticator"

    _, out, rows = fixture_run(tmp_path, cases, monkeypatch, control=cid, mutate=mutate)
    private_path = None
    if private:
        private_path = tmp_path / "private.json"
        private_path.write_text(json.dumps(private))
        private_path.chmod(0o600)
    path = tmp_path / "plan.json"
    plan = build_plan(out, path, remediation_inputs=private_path)
    # Admission is mocked only to exercise executor orchestration; no real SSH exists.
    # Real fixture admission rejection is separately tested by test_controls_v2.
    plan["test_only"] = False
    plan["source_run"]["source_mode"] = "ssh"
    plan["expected"] = {
        target: {"machine_id": "SYNTHETIC-" + target, "phase": 0}
        for target in plan["source_run"]["node_targets"]
    }
    (out / "run.json").write_text(json.dumps(plan["source_run"]))
    path.write_text(json.dumps(plan))
    monkeypatch.setattr(provenance, "verify", lambda *args: None)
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
    from cis_lab.inputs import nodes_from_inventory
    from config.render import load_mapping

    _, nodes, _ = nodes_from_inventory(plan["source_run"]["inventory"])
    policy = load_mapping(plan["source_run"]["policy_ref"])

    class Transport:
        def __init__(self):
            self.credentials = {"username": "lab_dba", "password": "SYNTHETIC ONLY"}
            self.states = deepcopy(plan["expected"])
            self.calls = []

        def request(self, target, operation, **fields):
            self.calls.append((target, operation, fields))
            if operation == "inspect-general":
                return deepcopy(self.states[target])
            assert operation == "execute-general"
            assert fields["signed_approval_verified"] is True
            assert fields["expected"] == self.states[target]
            assert fields["policy"] == policy
            if cid == "5.1":
                phase = fields["tls_phase"]
                number = {"accept": 1, "encrypt": 2, "enforce": 3}[phase]
                if number > 1:
                    assert all(v["phase"] >= number - 1 for v in self.states.values())
                self.states[target]["phase"] = number
            else:
                self.states[target]["phase"] = 1
            return {
                "transaction": fields["transaction"],
                "changed": True,
                "phase": "SYNTHETIC",
            }

    transport = Transport()
    monkeypatch.setattr(
        executor, "transport_for", lambda *args, **kwargs: (transport, nodes, policy)
    )
    return path, plan, transport, private_path


def test_general_executor_sends_correct_actions_to_every_node(
    tmp_path, cases, monkeypatch
):
    path, plan, transport, _ = synthetic_plan(tmp_path, cases, monkeypatch, "2.1")
    receipt = executor.apply(path, out=tmp_path / "receipt.json", credentials_file=None)
    assert receipt["complete"]
    mutations = [c for c in transport.calls if c[1] == "execute-general"]
    assert len(mutations) == 3
    assert all(
        c[2]["actions"][0]["parameters"] == {"authenticator": "PasswordAuthenticator"}
        for c in mutations
    )


def test_tls_rollout_finishes_all_nodes_in_a_phase_before_the_next(
    tmp_path, cases, monkeypatch
):
    path, plan, transport, private = synthetic_plan(
        tmp_path, cases, monkeypatch, "5.1", private_document()
    )
    receipt = executor.apply(
        path,
        out=tmp_path / "receipt.json",
        credentials_file=None,
        remediation_inputs=private,
    )
    mutations = [c for c in transport.calls if c[1] == "execute-general"]
    assert [c[2]["tls_phase"] for c in mutations] == ["accept"] * 3 + [
        "encrypt"
    ] * 3 + ["enforce"] * 3
    assert receipt["complete"] and all(
        s["phase"] == 3 for s in transport.states.values()
    )


def test_changed_private_inputs_are_rejected_before_node_operations(
    tmp_path, cases, monkeypatch
):
    path, plan, transport, private = synthetic_plan(
        tmp_path, cases, monkeypatch, "5.1", private_document()
    )
    private.write_text(private.read_text() + "\n")
    with pytest.raises(ValueError, match="inputs changed"):
        executor.apply(
            path,
            out=tmp_path / "receipt.json",
            credentials_file=None,
            remediation_inputs=private,
        )
    assert not transport.calls


def test_sensitive_signature_requirement_cannot_be_removed(
    tmp_path, cases, monkeypatch
):
    path, plan, transport, _ = synthetic_plan(tmp_path, cases, monkeypatch, "2.1")
    plan["actions"][0]["signed_approval_required"] = False
    path.write_text(json.dumps(plan))
    with pytest.raises(ValueError, match="approval requirement"):
        executor.apply(path, out=tmp_path / "receipt.json", credentials_file=None)
    assert not transport.calls
