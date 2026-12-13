"""End-to-end runner, provenance and failure tests; no network or node writes."""
import copy
import json
from pathlib import Path
import subprocess
from unittest.mock import patch
import pytest
import yaml
from cis_lab import cli
from cis_lab.assessment import cluster_roles
from checks.auth.checker import run_all_checks

ROOT = Path(__file__).resolve().parents[1]


def test_topology_renderer_preserves_security_namespaces():
    from config.render import merge_cassandra_yaml
    base = {"authenticator": "AllowAllAuthenticator",
            "server_encryption_options": {"internode_encryption": "none"},
            "client_encryption_options": {"enabled": False}}
    merged = merge_cassandra_yaml(base, {
        "endpoint_snitch": "GossipingPropertyFileSnitch",
        "allocate_tokens_for_local_replication_factor": 1}, "TV1")
    assert all(merged[key] == value for key, value in base.items())
    assert merged["endpoint_snitch"] == "GossipingPropertyFileSnitch"
    for owner in ("TV2", "TV3", "TV4"):
        with pytest.raises(PermissionError):
            merge_cassandra_yaml(base, {"endpoint_snitch": "SimpleSnitch"}, owner)


def audit(tmp_path, policy, fixture, modules=None):
    policy_path, facts = tmp_path / "policy.yml", tmp_path / "facts.json"
    policy_path.write_text(yaml.safe_dump(policy))
    facts.write_text(json.dumps(fixture))
    out = tmp_path / "run"
    arguments = ["audit", "--inventory", str(ROOT / "inventories/dev.yml"),
                 "--policy", str(policy_path), "--fixture", str(facts), "--out", str(out)]
    if modules:
        arguments += ["--modules", modules]
    with patch("subprocess.run", side_effect=AssertionError("Offline audit must not spawn processes")), \
            patch("socket.socket", side_effect=AssertionError("Offline audit must not connect")):
        code = cli.main(arguments)
    return code, out, json.loads((out / "results.json").read_text())


def test_all_twenty_controls_and_one_cluster_conclusion(tmp_path, full_policy, full_fixture):
    code, out, rows = audit(tmp_path, full_policy, full_fixture)
    assert code == 0
    assert len(rows) == 50
    assert len({r["control_id"] for r in rows}) == 20
    assert {r["status"] for r in rows} == {"PASS"}
    assert len({r["run_id"] for r in rows}) == 1
    for control in ("3.3", "3.6", "3.7", "3.8", "5.1"):
        selected = [r for r in rows if r["control_id"] == control]
        assert len(selected) == 1 and selected[0]["target"] == "Test Cluster"
    assert all("FIXTURE" in r["evidence"] for r in rows)
    assert "FIXTURE" in (out / "report.html").read_text()
    assert cli.main(["plan", "--input", str(out / "results.json"), "--out", str(tmp_path / "plan.json")]) == 0
    assert cli.main(["report", "--input", str(out / "results.json"), "--out", str(out / "report.pdf")]) == 0
    assert (out / "report.pdf").read_bytes().startswith(b"%PDF")


def test_one_node_error_prevents_cluster_tls_pass(tmp_path, full_policy, full_fixture):
    full_fixture["nodes"]["cass-dev2"]["assessment"]["tls_peers"] = {"error": "TIMEOUT"}
    code, out, rows = audit(tmp_path, full_policy, full_fixture)
    assert code == 2
    assert next(r for r in rows if r["control_id"] == "5.1")["status"] == "ERROR"


def test_unapproved_policy_never_creates_pass(tmp_path, full_policy, full_fixture):
    full_policy["approved_by"] = None
    code, out, rows = audit(tmp_path, full_policy, full_fixture)
    assert code == 3
    assert not any(r["status"] == "PASS" for r in rows)


def test_pending_policy_cannot_hide_datacenter_collection_error(tmp_path, full_policy, full_fixture):
    full_policy["approved_by"] = None
    for node in full_fixture["nodes"].values():
        node["access_snapshot"]["datacenter"]["cass-dev2"] = {"error": "SSH_FAILED"}
    code, _, rows = audit(tmp_path, full_policy, full_fixture)
    assert code == 2
    assert next(row for row in rows if row["control_id"] == "3.6")["status"] == "ERROR"


def test_live_probe_error_has_saved_safe_evidence(tmp_path, full_policy, full_fixture, monkeypatch):
    policy = tmp_path / "policy.yml"
    policy.write_text(yaml.safe_dump(full_policy))
    facts = full_fixture["nodes"]
    observed = {name: node["assessment"] for name, node in facts.items()}
    observed["cass-dev1"]["audit_event"] = {"error": "FileNotFoundError"}
    monkeypatch.setattr(cli, "collect_nodes", lambda *args: facts)
    monkeypatch.setattr("cis_lab.assessment.collect_assessment", lambda *args: observed)
    out = tmp_path / "live-error"
    with patch("subprocess.run", side_effect=AssertionError("No actual SSH in regression test")):
        code = cli.main(["audit", "--inventory", str(ROOT / "inventories/dev.yml"),
                         "--policy", str(policy), "--modules", "observability_tls", "--out", str(out)])
    assert code == 2
    evidence = json.loads((out / "evidence/cass-dev1-audit_event.json").read_text())
    assert evidence == {"error": "FileNotFoundError"}


def test_missing_observation_errors_without_network(tmp_path, full_policy, full_fixture):
    full_fixture["nodes"]["cass-dev1"]["assessment"].pop("settings")
    code, out, rows = audit(tmp_path, full_policy, full_fixture)
    assert code == 2
    assert next(r for r in rows if r["control_id"] == "2.1" and r["target"] == "cass-dev1")["status"] == "ERROR"


def test_cluster_role_completeness_requires_every_node(full_fixture):
    observations = {name: node["assessment"] for name, node in full_fixture["nodes"].items()}
    assert cluster_roles(observations)["complete"] is True
    observations["cass-dev2"]["roles"] = {"error": "SSH_FAILED"}
    assert cluster_roles(observations).get("error")


def test_changed_topology_or_roles_cannot_be_aggregated(full_fixture):
    observations = {name: node["assessment"] for name, node in full_fixture["nodes"].items()}
    observations["cass-dev2"]["roles"] = copy.deepcopy(observations["cass-dev2"]["roles"])
    observations["cass-dev2"]["roles"]["cluster_hosts"] = []
    assert cluster_roles(observations).get("error")


def test_auth_separation_and_default_login(full_fixture, full_policy):
    facts = full_fixture["nodes"]["cass-dev1"]
    rows = {r["control_id"]: r for r in run_all_checks("node", full_policy, facts=facts)}
    assert rows["3.1"]["status"] == rows["3.2"]["status"] == "PASS"
    next(r for r in facts["assessment"]["roles"]["roles"] if r["role"] == "cassandra")["is_superuser"] = True
    facts["assessment"]["default_password"]["default_login"] = "ACCEPTED"
    rows = {r["control_id"]: r for r in run_all_checks("node", full_policy, facts=facts)}
    assert rows["3.1"]["status"] == rows["3.2"]["status"] == "FAIL"


def test_default_login_transport_failure_is_error(full_fixture, full_policy):
    full_fixture["nodes"]["cass-dev1"]["assessment"]["default_password"] = {"error": "TLS_ERROR"}
    rows = run_all_checks("node", full_policy, facts=full_fixture["nodes"]["cass-dev1"])
    assert next(r for r in rows if r["control_id"] == "3.2")["status"] == "ERROR"


def test_placeholder_satisfies_merged_schema():
    cli.validate_results([cli.placeholder("auth", "3.1", "node", "run", "policy", "NOT_IMPLEMENTED", "No collector")])


def test_renderer_merges_owned_dictionaries_and_rejects_duplicates(tmp_path):
    from config.render import main
    base, auth, logging, out = [tmp_path / name for name in ("base.yml", "auth.yml", "logging.yml", "out.yml")]
    base.write_text("cluster_name: example\n")
    auth.write_text("TV2: {authenticator: PasswordAuthenticator}\n")
    logging.write_text("TV4: {audit_logging_options: {enabled: true}}\n")
    assert main(["--base", str(base), "--updates", str(auth), str(logging), "--out", str(out)]) == 0
    assert yaml.safe_load(out.read_text())["audit_logging_options"]["enabled"] is True
    with pytest.raises(SystemExit):
        main(["--base", str(base), "--updates", str(auth), str(auth), "--out", str(tmp_path / "invalid.yml")])


def test_audit_never_overwrites_an_existing_run(tmp_path, full_policy, full_fixture):
    _, out, _ = audit(tmp_path, full_policy, full_fixture)
    original = (out / "results.json").read_bytes()
    assert cli.main(["audit", "--inventory", str(ROOT / "inventories/dev.yml"),
                     "--policy", str(tmp_path / "policy.yml"), "--fixture", str(tmp_path / "facts.json"),
                     "--out", str(out)]) == 2
    assert (out / "results.json").read_bytes() == original


def test_short_or_username_equal_secret_is_always_masked():
    from cis_lab.connection import _mask
    assert "tiny" not in _mask("password=tiny", "tiny", "tiny")
    assert "123" not in _mask("password=123", "123")


def test_cis_3_1_rejects_unapproved_superuser_even_without_vendor_admin(full_fixture, full_policy):
    facts = full_fixture["nodes"]["cass-dev1"]
    facts["assessment"]["roles"]["roles"].append(
        {"role": "rogue_admin", "is_superuser": True, "can_login": True, "member_of": []})
    rows = run_all_checks("node", full_policy, facts=facts)
    assert next(row for row in rows if row["control_id"] == "3.1")["status"] == "FAIL"


def test_python_minimum_alone_does_not_prove_cis_update_compliance(full_fixture, full_policy):
    from checks.platform.checker import run_all_checks as platform_checks
    full_policy["platform"]["update_review"].pop("1.3")
    rows = platform_checks("node", full_policy, facts=full_fixture["nodes"]["cass-dev1"])
    assert next(row for row in rows if row["control_id"] == "1.3")["status"] == "NEEDS_REVIEW"


@pytest.mark.parametrize("module,count", [("platform", 21), ("auth", 12), ("access", 7), ("observability_tls", 10)])
def test_individual_module_runs_on_shared_cluster(tmp_path, full_policy, full_fixture, module, count):
    code, out, rows = audit(tmp_path, full_policy, full_fixture, modules=module)
    assert code == 0 and len(rows) == count
    assert {row["control_id"] for row in rows} == set(cli.REGISTRY[module][1])
