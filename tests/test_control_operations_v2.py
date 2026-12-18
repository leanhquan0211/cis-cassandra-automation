"""Real file changes in a temporary sandbox, no node or cloud operations."""

from contextlib import nullcontext
from copy import deepcopy
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import pytest
import yaml
from cis_lab import node_mutations as node
from controls.cis_4_1 import remediation as logging_repair
from controls.cis_4_2 import remediation as audit_repair

REAL_WATCHDOG = node.watchdog


class Context:
    def __init__(self, folder):
        self.cache = {}
        self.request = {"peer_ips": ["192.0.2.1"]}
        self.variables = {"ansible_host": "192.0.2.1"}
        self.log = folder / "logback.xml"
        self.yaml = folder / "cassandra.yaml"
        self.levels = {"ROOT": "INFO"}
        self.log.write_text('<configuration><root level="INFO"/></configuration>')
        self.yaml.write_text(
            "authenticator: PasswordAuthenticator\naudit_logging_options:\n  enabled: true\n"
        )
        self.pid = 123

    def logback_path(self):
        return self.log

    def config(self):
        return yaml.safe_load(self.yaml.read_text())

    def metadata(self):
        return {
            "machine_id": "SYNTHETIC",
            "logback_path": str(self.log),
            "config_sha256": node.sha(self.yaml.read_bytes()),
            "logback_sha256": node.sha(self.log.read_bytes()),
        }

    def command(self, argv, timeout=25):
        if argv[0] == "systemctl" and argv[1] == "show":
            return "MainPID=" + str(self.pid)
        if argv[0] == "systemctl" and argv[1] == "restart":
            self.pid += 1
            self.levels["ROOT"] = ET.parse(self.log).getroot().find("root").get("level")
            return ""
        if argv[-1] == "getlogginglevels":
            return "\n".join(n + " " + v for n, v in self.levels.items())
        if argv[-1] == "status":
            return "UN 192.0.2.1 data"
        if "setlogginglevel" in argv:
            self.levels[argv[-2]] = argv[-1]
            return ""
        raise AssertionError("Unexpected operation: " + str(argv))


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    ctx = Context(tmp_path)
    monkeypatch.setattr(node, "BASE", tmp_path / "transactions")
    monkeypatch.setattr(node, "ALLOWED_FILES", {str(ctx.log), str(ctx.yaml)})
    monkeypatch.setattr(
        node,
        "protected_state",
        lambda ctx: {"identities": "UNCHANGED", "tls": "UNCHANGED"},
    )
    monkeypatch.setattr(node, "watchdog", lambda *a: None)
    return ctx


def request(ctx, kind, identifier):
    return {
        "kind": kind,
        "transaction": identifier * 32,
        "ttl": 180,
        "expected": node.inspect(ctx),
        "actions": [
            {
                "control_id": "4.1",
                "parameters": {
                    "loggers": ["ROOT"],
                    "level": "OFF" if kind == "fault" else "INFO",
                },
            }
        ],
    }


def test_fault_then_policy_remediation_changes_real_sandbox_files(sandbox):
    ctx = sandbox
    original_mode = ctx.log.stat().st_mode
    fault = request(ctx, "fault", "a")
    result = node.perform(fault, ctx)
    assert result["fault"] and ctx.levels["ROOT"] == "OFF"
    assert ET.parse(ctx.log).getroot().find("root").get("level") == "OFF"
    repair = request(ctx, "remediation", "b")
    result = node.perform(repair, ctx)
    assert not result["recovery_used"] and result["restart"]
    assert ctx.levels["ROOT"] == "INFO"
    assert ctx.log.stat().st_mode == original_mode
    assert not (node.BASE / "active.json").exists()
    state = json.loads((node.BASE / ("a" * 32) / "state.json").read_text())
    assert state["phase"] == "REMEDIATED"


def test_stale_state_is_refused_before_writing(sandbox):
    ctx = sandbox
    value = request(ctx, "fault", "a")
    before = ctx.log.read_bytes()
    ctx.levels["ROOT"] = "DEBUG"
    with pytest.raises(ValueError, match="changed"):
        node.perform(value, ctx)
    assert ctx.log.read_bytes() == before and not node.BASE.exists()


def test_recovery_restores_owned_fault_only(sandbox):
    ctx = sandbox
    original = ctx.log.read_bytes()
    node.perform(request(ctx, "fault", "a"), ctx)
    folder = node.BASE / ("a" * 32)
    state = json.loads((folder / "state.json").read_text())
    result = node.restore(folder, state, ctx)
    assert (
        result["recovered"]
        and ctx.log.read_bytes() == original
        and ctx.levels["ROOT"] == "INFO"
    )


def test_recovery_never_overwrites_unrelated_file_change(sandbox):
    ctx = sandbox
    node.perform(request(ctx, "fault", "a"), ctx)
    folder = node.BASE / ("a" * 32)
    state = json.loads((folder / "state.json").read_text())
    ctx.log.write_text('<configuration><root level="WARN"/></configuration>')
    changed = ctx.log.read_bytes()
    with pytest.raises(ValueError, match="drift"):
        node.restore(folder, state, ctx)
    assert ctx.log.read_bytes() == changed


def test_fault_requires_no_existing_transaction(sandbox):
    ctx = sandbox
    node.perform(request(ctx, "fault", "a"), ctx)
    before = ctx.log.read_bytes()
    with pytest.raises(ValueError, match="already active"):
        node.perform(request(ctx, "fault", "b"), ctx)
    assert ctx.log.read_bytes() == before


def test_xml_repair_preserves_other_settings_and_refuses_entities():
    raw = b'<configuration><appender name="A"/><root level="OFF"/><logger name="one" level="OFF"/></configuration>'
    changed = logging_repair.render(raw, {"ROOT": "INFO", "one": "INFO"})
    root = ET.fromstring(changed)
    assert root.find("appender").get("name") == "A"
    assert root.find("root").get("level") == root.find("logger").get("level") == "INFO"
    with pytest.raises(ValueError):
        logging_repair.render(b"<!DOCTYPE x><configuration/>", {"ROOT": "INFO"})


def test_audit_candidate_changes_only_enabled_and_preserves_security():
    config = {
        "authenticator": "PasswordAuthenticator",
        "authorizer": "CassandraAuthorizer",
        "server_encryption_options": {
            "internode_encryption": "all",
            "keystore_password": "SYNTHETIC",
        },
        "audit_logging_options": {
            "enabled": False,
            "logger": {"class_name": "CustomLogger"},
            "excluded_categories": "QUERY",
        },
    }
    ctx = type("C", (), {"config": lambda self: deepcopy(config)})()
    candidate = audit_repair.candidate(ctx, True)
    changed = yaml.safe_load(candidate["files"]["/etc/cassandra/cassandra.yaml"])
    expected = deepcopy(config)
    expected["audit_logging_options"]["enabled"] = True
    assert changed == expected


def test_fault_scope_never_accepts_auth_tls_or_role_operations(sandbox):
    ctx = sandbox
    value = request(ctx, "fault", "a")
    value["actions"] = [
        {"control_id": "2.1", "parameters": {"authenticator": "AllowAllAuthenticator"}}
    ]
    before = ctx.yaml.read_bytes()
    with pytest.raises(ValueError, match="Unsupported"):
        node.perform(value, ctx)
    assert ctx.yaml.read_bytes() == before


def test_repair_preserves_file_acl_xattrs_and_owner(sandbox):
    import os

    ctx = sandbox
    os.setxattr(ctx.log, "user.cis-test", b"UNCHANGED")
    before = node.file_state(ctx.log)
    node.perform(request(ctx, "fault", "a"), ctx)
    node.perform(request(ctx, "remediation", "b"), ctx)
    after = node.file_state(ctx.log)
    assert {k: after[k] for k in ("uid", "gid", "mode", "xattrs")} == {
        k: before[k] for k in ("uid", "gid", "mode", "xattrs")
    }


def test_partial_failure_recovers_original_file_and_runtime(sandbox, monkeypatch):
    ctx = sandbox
    before = ctx.log.read_bytes()
    original = ctx.command

    def failing(argv, timeout=25):
        if "setlogginglevel" in argv and argv[-1] == "OFF":
            raise ValueError("SYNTHETIC COMMAND FAILURE")
        return original(argv, timeout)

    monkeypatch.setattr(ctx, "command", failing)
    with pytest.raises(ValueError, match="SYNTHETIC"):
        node.perform(request(ctx, "fault", "a"), ctx)
    assert ctx.log.read_bytes() == before and ctx.levels["ROOT"] == "INFO"
    state = json.loads((node.BASE / ("a" * 32) / "state.json").read_text())
    assert state["phase"] == "RECOVERED" and not (node.BASE / "active.json").exists()


def test_real_watchdog_process_recovers_expired_sandbox_fault(sandbox, monkeypatch):
    import time

    ctx = sandbox
    original = ctx.log.read_bytes()
    node.perform(request(ctx, "fault", "a"), ctx)
    folder = node.BASE / ("a" * 32)
    state = json.loads((folder / "state.json").read_text())
    state["expires_epoch"] = 0
    node.write_state(folder, state)
    monkeypatch.setattr(node, "locked", lambda: nullcontext())
    REAL_WATCHDOG(folder, ctx)
    end = time.monotonic() + 5
    while time.monotonic() < end:
        state = json.loads((folder / "state.json").read_text())
        if state["phase"] != "FAULTED":
            break
        time.sleep(0.05)
    assert state["phase"] == "RECOVERED"
    assert ctx.log.read_bytes() == original and not (node.BASE / "active.json").exists()


def test_expired_authorization_is_refused_before_writing(sandbox):
    ctx = sandbox
    value = request(ctx, "fault", "a")
    value["approval_expires_at_utc"] = "2000-01-01T00:00:00Z"
    before = ctx.log.read_bytes()
    with pytest.raises(ValueError, match="expired"):
        node.perform(value, ctx)
    assert ctx.log.read_bytes() == before and not node.BASE.exists()
