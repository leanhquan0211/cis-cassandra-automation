import json
import pytest
from checks.observability_tls.checker import run_all_checks
from checks.access.common import validate_results


def results(full_fixture, full_policy):
    return {r["control_id"]: r for r in validate_results(run_all_checks(
        "cass-dev1", full_policy, facts=full_fixture["nodes"]["cass-dev1"], run_id="test"))}


def test_full_live_evidence_passes(full_fixture, full_policy):
    assert all(r["status"] == "PASS" and r["owner"] == "TV4" for r in results(full_fixture, full_policy).values())


@pytest.mark.parametrize("mode,optional", [("none", False), ("dc", False), ("rack", False), ("all", True)])
def test_internode_policy_never_accepts_partial_or_optional_tls(full_fixture, full_policy, mode, optional):
    config = full_fixture["nodes"]["cass-dev1"]["assessment"]["settings"]["config"]
    config["server_encryption_options"].update(internode_encryption=mode, optional=optional)
    assert results(full_fixture, full_policy)["5.1"]["status"] == "FAIL"


@pytest.mark.parametrize("kind,control", [("logging", "4.1"), ("audit_event", "4.2"), ("tls_peers", "5.1"), ("client_tls", "5.2")])
def test_probe_failures_are_errors(full_fixture, full_policy, kind, control):
    full_fixture["nodes"]["cass-dev1"]["assessment"][kind] = {"error": "TIMEOUT"}
    assert results(full_fixture, full_policy)[control]["status"] == "ERROR"


def test_no_fresh_audit_event_needs_review(full_fixture, full_policy):
    full_fixture["nodes"]["cass-dev1"]["assessment"]["audit_event"]["event_verified"] = False
    assert results(full_fixture, full_policy)["4.2"]["status"] == "NEEDS_REVIEW"


def test_yaml_alone_does_not_prove_tls(full_fixture, full_policy):
    full_fixture["nodes"]["cass-dev1"]["assessment"]["tls_peers"] = {"complete": False, "checks": []}
    assert results(full_fixture, full_policy)["5.1"]["status"] == "NEEDS_REVIEW"


def test_plaintext_accepted_is_failure(full_fixture, full_policy):
    full_fixture["nodes"]["cass-dev1"]["assessment"]["client_tls"]["plaintext_status"] = "ACCEPTED"
    assert results(full_fixture, full_policy)["5.2"]["status"] == "FAIL"


def test_log_off_and_audit_disabled_fail(full_fixture, full_policy):
    observations = full_fixture["nodes"]["cass-dev1"]["assessment"]
    observations["logging"]["levels"]["ROOT"] = "OFF"
    observations["settings"]["config"]["audit_logging_options"]["enabled"] = False
    rows = results(full_fixture, full_policy)
    assert rows["4.1"]["status"] == rows["4.2"]["status"] == "FAIL"


def test_evidence_redacts_keystore_secrets(full_fixture, full_policy):
    cfg = full_fixture["nodes"]["cass-dev1"]["assessment"]["settings"]["config"]
    cfg["server_encryption_options"]["keystore_password"] = "fixture-sensitive-value"
    assert "fixture-sensitive-value" not in json.dumps(results(full_fixture, full_policy))


@pytest.mark.parametrize("protocols,status", [(["TLSv1", "TLSv1.2"], "FAIL"), (None, "NEEDS_REVIEW")])
def test_negotiated_tls_does_not_hide_weak_server_protocols(full_fixture, full_policy, protocols, status):
    cfg = full_fixture["nodes"]["cass-dev1"]["assessment"]["settings"]["config"]
    for key in ("server_encryption_options", "client_encryption_options"):
        if protocols is None:
            cfg[key].pop("accepted_protocols")
        else:
            cfg[key]["accepted_protocols"] = protocols
    rows = results(full_fixture, full_policy)
    assert rows["5.1"]["status"] == rows["5.2"]["status"] == status


def test_explicit_legacy_protocol_is_added_to_accepted_list_by_cassandra(full_fixture, full_policy):
    cfg = full_fixture["nodes"]["cass-dev1"]["assessment"]["settings"]["config"]
    cfg["server_encryption_options"]["protocol"] = "TLSv1"
    assert results(full_fixture, full_policy)["5.1"]["status"] == "FAIL"


def test_peer_hostname_verification_is_required(full_fixture, full_policy):
    cfg = full_fixture["nodes"]["cass-dev1"]["assessment"]["settings"]["config"]
    cfg["server_encryption_options"]["require_endpoint_verification"] = False
    assert results(full_fixture, full_policy)["5.1"]["status"] == "FAIL"
