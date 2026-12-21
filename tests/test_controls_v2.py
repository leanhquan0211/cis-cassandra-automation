"""CIS-derived acceptance cases, pending Manual review and immutable evidence."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
import yaml
from cis_lab.registry import CONTROLS, select
from cis_lab.commands import main
from cis_lab.review import record_review, finalize
from cis_lab.inputs import digest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def cases():
    policy = yaml.safe_load(
        (ROOT / "policies/team-tv1-tv2-tv3-20261214.yml").read_text(encoding="utf-8")
    )
    now = datetime.now(timezone.utc)
    policy.update(
        approved_by="FIXTURE ONLY",
        approved_at=(now - timedelta(days=1)).isoformat(),
        review_due=(now + timedelta(days=7)).date().isoformat(),
    )
    for entry in policy["platform"]["update_review"].values():
        entry.update(
            reviewed_at=(now - timedelta(hours=1)).isoformat(),
            expires_at=(now + timedelta(days=1)).isoformat(),
        )
    account = {
        "exists": True,
        "user": "cassandra",
        "group": "cassandra",
        "uid": 998,
        "gid": 998,
        "group_gid": 998,
        "member": True,
    }
    service = {
        "active": True,
        "pid": 1000,
        "uid": 998,
        "gid": 998,
        "is_cassandra": True,
        "unit_user": "cassandra",
        "unit_group": "cassandra",
    }
    privileges = {
        "service": service,
        "groups": ["cassandra"],
        "capabilities": {"CapEff": 0, "CapPrm": 0, "CapAmb": 0},
        "sudo_grants_present": False,
        "sudo_review_complete": True,
    }
    roles = [
        {k: deepcopy(r[k]) for k in ("role", "is_superuser", "can_login", "member_of")}
        for r in policy["access"]["approved_roles"]
    ]
    grants = [
        dict(g, role=r["role"])
        for r in policy["access"]["approved_roles"]
        for g in r["permissions"]
    ]
    role_data = {
        "complete": True,
        "roles": roles,
        "permissions": grants,
        "host_id": "h1",
        "cluster_name": "FixtureCluster",
        "cluster_hosts": ["h1", "h2", "h3"],
        "cassandra_version": "4.0.21",
    }
    data = {
        "1.1": account,
        "1.2": {"version": "1.8.0_514", "vendor": "Temurin"},
        "1.3": {
            "version": "3.10.12",
            "executable": "/usr/bin/python3.10",
            "ubuntu_packages": {
                "ok": True,
                "versions": deepcopy(policy["platform"]["python_security"]["packages"]),
            },
        },
        "1.4": {"version": "4.0.21"},
        "1.5": privileges,
        "1.6": {"synchronized": True, "offset_ms": 1500, "source": "chrony"},
        "2.1": {"authenticator": "PasswordAuthenticator"},
        "2.2": {"authorizer": "CassandraAuthorizer"},
        "3.1": role_data,
        "3.2": {"known_login_succeeded": True, "default_login": "AUTH_FAILED"},
        "3.3": role_data,
        "3.4": {"account": account, "privileges": privileges},
        "3.5": {
            "config": {"listen_address": "192.168.56.11", "rpc_address": "0.0.0.0"},
            "sockets": [],
        },
        "3.6": {
            "authenticator": "PasswordAuthenticator",
            "network_authorizer": "CassandraNetworkAuthorizer",
        },
        "3.7": role_data,
        "3.8": role_data,
        "4.1": {
            "levels": {"ROOT": "INFO"},
            "config_file": "/etc/cassandra/logback.xml",
        },
        "4.2": {"enabled": True},
        "5.1": {"internode_encryption": "all"},
        "5.2": {"enabled": True, "optional": False},
    }
    return policy, deepcopy(data)


@pytest.mark.parametrize("cid", list(CONTROLS))
def test_each_cis_technical_baseline(cid, cases):
    policy, data = cases
    assert CONTROLS[cid].implementation().evaluate(data[cid], policy).status == "PASS"


@pytest.mark.parametrize("level", ["ALL", "TRACE", "DEBUG", "INFO", "WARN", "ERROR"])
def test_cis_4_1_accepts_all_non_off_levels(level):
    assert (
        CONTROLS["4.1"]
        .implementation()
        .evaluate({"levels": {"ROOT": level}}, {})
        .status
        == "PASS"
    )


@pytest.mark.parametrize("mode", ["all", "dc", "rack"])
def test_cis_5_1_accepts_each_documented_mode(mode):
    assert (
        CONTROLS["5.1"]
        .implementation()
        .evaluate({"internode_encryption": mode}, {})
        .status
        == "PASS"
    )


@pytest.mark.parametrize("optional", [True, False])
def test_cis_5_2_audit_accepts_enabled_even_when_optional(optional):
    assert (
        CONTROLS["5.2"]
        .implementation()
        .evaluate({"enabled": True, "optional": optional}, {})
        .status
        == "PASS"
    )


@pytest.mark.parametrize(
    "cid,change",
    [
        ("1.1", lambda d: d.update(exists=False)),
        ("1.5", lambda d: d["service"].update(uid=0)),
        ("1.6", lambda d: d.update(synchronized=False)),
        ("2.1", lambda d: d.update(authenticator="AllowAllAuthenticator")),
        ("2.2", lambda d: d.update(authorizer="AllowAllAuthorizer")),
        (
            "3.1",
            lambda d: next(r for r in d["roles"] if r["role"] == "cassandra").update(
                is_superuser=True
            ),
        ),
        ("3.2", lambda d: d.update(default_login="ACCEPTED")),
        (
            "3.3",
            lambda d: d["roles"].append(
                {
                    "role": "unknown",
                    "can_login": True,
                    "is_superuser": False,
                    "member_of": [],
                }
            ),
        ),
        ("3.4", lambda d: d["privileges"]["service"].update(uid=0)),
        ("3.5", lambda d: d["config"].update(listen_address="0.0.0.0")),
        ("3.6", lambda d: d.update(network_authorizer="AllowAllNetworkAuthorizer")),
        (
            "3.7",
            lambda d: d["roles"].append(
                {
                    "role": "unknown",
                    "can_login": True,
                    "is_superuser": False,
                    "member_of": [],
                }
            ),
        ),
        (
            "3.8",
            lambda d: next(r for r in d["roles"] if r["role"] == "app_reader").update(
                is_superuser=True
            ),
        ),
        ("4.1", lambda d: d["levels"].update(ROOT="OFF")),
        ("4.2", lambda d: d.update(enabled=False)),
        ("5.1", lambda d: d.update(internode_encryption="none")),
        ("5.2", lambda d: d.update(enabled=False)),
    ],
)
def test_known_cis_findings_fail(cid, change, cases):
    policy, data = cases
    change(data[cid])
    assert CONTROLS[cid].implementation().evaluate(data[cid], policy).status == "FAIL"


def fixture_run(
    tmp_path,
    cases,
    monkeypatch,
    *,
    control=None,
    mutate=None,
    limit=None,
    review_file=None,
    confirm_manual=False,
    valid_hours=24,
):
    policy, data = cases
    policy_path = tmp_path / "policy.yml"
    policy_path.write_text(yaml.safe_dump(policy, allow_unicode=True), encoding="utf-8")
    nodes = {}
    for index, name in enumerate(["cass-dev1", "cass-dev2", "cass-int3"], 1):
        values = deepcopy(data)
        for cid in ["3.1", "3.3", "3.7", "3.8"]:
            values[cid]["host_id"] = "h" + str(index)
        observations = {
            cid: {"ok": True, "data": value} for cid, value in values.items()
        }
        nodes[name] = {
            "observations": observations,
            "metadata": {"machine_id": "SYNTHETIC-" + name},
        }
    if mutate:
        mutate(nodes)
    path = tmp_path / "facts.json"
    path.write_text(
        json.dumps({"format": "cis-observations-v2", "nodes": nodes}), encoding="utf-8"
    )
    out = tmp_path / "run"
    command = [
        "audit",
        "--inventory",
        str(ROOT / "inventories/dev.yml"),
        "--policy",
        str(policy_path),
        "--fixture",
        str(path),
        "--out",
        str(out),
        "--color",
        "never",
        "--review-file",
        str(review_file or tmp_path / "manual-review.yml"),
    ]
    if control:
        command += ["--control", control]
    if limit:
        command += ["--limit", limit]
    if confirm_manual:
        command += ["--confirm-manual", "--valid-hours", str(valid_hours)]
    import subprocess

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **k: pytest.fail("Fixture must not execute processes"),
    )
    status = main(command)
    rows = json.loads((out / "results.json").read_text(encoding="utf-8"))
    return status, out, rows


def test_full_run_has_50_rows_and_16_pending_manual_records(
    tmp_path, cases, monkeypatch, capsys
):
    code, out, rows = fixture_run(tmp_path, cases, monkeypatch)
    assert code == 3 and len(rows) == 50 and len({r["control_id"] for r in rows}) == 20
    assert sum(r["status"] == "PASS" for r in rows) == 34
    assert sum(r["status"] == "NEEDS_REVIEW" for r in rows) == 16
    assert all(r["technical_status"] == "PASS" for r in rows)
    assert all(r["schema_version"] == "2.0" for r in rows)
    assert "NOT_IMPLEMENTED" not in capsys.readouterr().out
    assert json.loads((out / "run.json").read_text())["full_benchmark"] is True


def test_one_cluster_node_failure_and_other_observations_remain_visible(
    tmp_path, cases, monkeypatch
):
    def mutate(nodes):
        nodes["cass-dev2"]["observations"]["5.1"]["data"]["internode_encryption"] = (
            "none"
        )

    code, out, rows = fixture_run(
        tmp_path, cases, monkeypatch, control="5.1", mutate=mutate
    )
    assert code == 1 and rows[0]["status"] == "FAIL"
    detail = rows[0]["actual"]["node_observations"]
    assert (
        detail["cass-dev1"]["status"] == "PASS"
        and detail["cass-dev2"]["status"] == "FAIL"
    )


def test_collection_failure_is_error_not_pass_or_fail(tmp_path, cases, monkeypatch):
    def mutate(nodes):
        nodes["cass-dev1"]["observations"]["4.1"] = {"ok": False, "error": "SSH_FAILED"}

    code, out, rows = fixture_run(
        tmp_path, cases, monkeypatch, control="4.1", mutate=mutate
    )
    assert (
        code == 2
        and next(r for r in rows if r["target"] == "cass-dev1")["status"] == "ERROR"
    )


def test_partial_run_is_never_labelled_full(tmp_path, cases, monkeypatch):
    code, out, rows = fixture_run(
        tmp_path, cases, monkeypatch, control="4.1", limit="cass-dev1"
    )
    meta = json.loads((out / "run.json").read_text())
    assert not meta["full_benchmark"] and not meta["complete_inventory"]


def test_manual_review_is_bound_and_does_not_change_raw_results(
    tmp_path, cases, monkeypatch
):
    code, out, rows = fixture_run(tmp_path, cases, monkeypatch, control="4.2")
    original = (out / "results.json").read_bytes()
    record_review(
        out,
        "4.2",
        "cass-dev1",
        "PASS",
        "SYNTHETIC TEST ONLY",
        confirm=True,
        answers={"enabled": True, "context": True},
    )
    final = json.loads(finalize(out).read_text(encoding="utf-8"))
    assert next(r for r in final if r["target"] == "cass-dev1")["status"] == "PASS"
    assert (
        next(r for r in final if r["target"] == "cass-dev2")["status"] == "NEEDS_REVIEW"
    )
    assert (out / "results.json").read_bytes() == original


def test_review_cannot_override_a_technical_failure(tmp_path, cases, monkeypatch):
    def mutate(nodes):
        nodes["cass-dev1"]["observations"]["4.2"]["data"]["enabled"] = False

    _, out, _ = fixture_run(tmp_path, cases, monkeypatch, control="4.2", mutate=mutate)
    with pytest.raises(ValueError):
        record_review(
            out,
            "4.2",
            "cass-dev1",
            "PASS",
            "SYNTHETIC",
            confirm=True,
            answers={"enabled": True, "context": True},
        )


def test_every_control_has_documents_and_manual_checklists():
    for control in CONTROLS.values():
        folder = ROOT / control.package.replace(".", "/")
        for name in ["CIS.md", "EXPLAIN.md", "audit.py", "remediation.py", "fault.py"]:
            assert (folder / name).is_file()
        assert (folder / "review.yml").is_file() == (control.assessment == "M")


def test_only_safe_faults_are_exposed():
    assert {
        c.id
        for c in CONTROLS.values()
        if c.implementation("fault").CAPABILITY["supported"]
    } == {"3.1", "3.3", "4.1", "4.2"}


def test_fixture_plans_cannot_be_applied(tmp_path, cases, monkeypatch):
    _, out, _ = fixture_run(tmp_path, cases, monkeypatch, control="4.1")
    from cis_lab.planning import build_plan

    path = tmp_path / "fault-plan.json"
    p = build_plan(out, path, kind="fault", controls="4.1", targets="cass-dev1")
    assert p["test_only"] and len(p["actions"]) == 1
    from cis_lab.executor import apply

    with pytest.raises(ValueError):
        apply(path, out=tmp_path / "receipt.json", credentials_file=None)


@pytest.mark.parametrize(
    "answers",
    [
        {},
        {"enabled": True},
        {"enabled": True, "context": False},
        {"enabled": "true", "context": True},
    ],
)
def test_manual_pass_requires_every_explicit_checklist_answer(
    tmp_path, cases, monkeypatch, answers
):
    _, out, _ = fixture_run(tmp_path, cases, monkeypatch, control="4.2")
    with pytest.raises(ValueError):
        record_review(
            out, "4.2", "cass-dev1", "PASS", "SYNTHETIC", confirm=True, answers=answers
        )
    assert not (out / "reviews").exists()


def test_manual_cannot_reclassify_collection_error_as_fail(
    tmp_path, cases, monkeypatch
):
    def mutate(nodes):
        nodes["cass-dev1"]["observations"]["4.2"] = {"ok": False, "error": "SSH_FAILED"}

    _, out, _ = fixture_run(tmp_path, cases, monkeypatch, control="4.2", mutate=mutate)
    with pytest.raises(ValueError, match="ERROR"):
        record_review(
            out,
            "4.2",
            "cass-dev1",
            "FAIL",
            "SYNTHETIC",
            confirm=True,
            answers={"enabled": False, "context": False},
        )


def test_manual_finalize_rejects_a_review_copied_from_another_run(
    tmp_path, cases, monkeypatch
):
    _, out, _ = fixture_run(tmp_path, cases, monkeypatch, control="4.2")
    path = record_review(
        out,
        "4.2",
        "cass-dev1",
        "PASS",
        "SYNTHETIC",
        confirm=True,
        answers={"enabled": True, "context": True},
    )
    value = json.loads(path.read_text())
    value["run_id"] = "run-another"
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError, match="another audit"):
        finalize(out)


def test_manual_finalize_rejects_a_target_not_in_the_audit(
    tmp_path, cases, monkeypatch
):
    _, out, _ = fixture_run(tmp_path, cases, monkeypatch, control="4.2")
    path = record_review(
        out,
        "4.2",
        "cass-dev1",
        "PASS",
        "SYNTHETIC",
        confirm=True,
        answers={"enabled": True, "context": True},
    )
    value = json.loads(path.read_text())
    value["target"] = "not-in-inventory"
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError, match="scope"):
        finalize(out)


def test_finalized_results_cannot_be_silently_replaced(tmp_path, cases, monkeypatch):
    _, out, _ = fixture_run(tmp_path, cases, monkeypatch, control="4.2")
    path = finalize(out)
    before = path.read_bytes()
    with pytest.raises(ValueError, match="already exist"):
        finalize(out)
    assert path.read_bytes() == before


def test_fixture_cannot_be_relabelled_live_to_execute_a_fault(
    tmp_path, cases, monkeypatch
):
    _, out, _ = fixture_run(tmp_path, cases, monkeypatch, control="4.1")
    from cis_lab.planning import build_plan
    from cis_lab.executor import apply

    path = tmp_path / "plan.json"
    plan = build_plan(out, path, kind="fault", controls="4.1", targets="cass-dev1")
    plan["test_only"] = False
    plan["source_run"]["source_mode"] = "ssh"
    plan["expected"] = {"cass-dev1": {}}
    (out / "run.json").write_text(json.dumps(plan["source_run"]))
    path.write_text(json.dumps(plan))
    with pytest.raises((ValueError, OSError)):
        apply(path, out=tmp_path / "receipt.json", credentials_file=None)
    assert not (tmp_path / "receipt.json").exists()


def test_unknown_logging_levels_cannot_pass():
    with pytest.raises(ValueError):
        CONTROLS["4.1"].implementation().evaluate({"levels": {"ROOT": "MALFORMED"}}, {})


def test_duplicate_module_selection_is_rejected():
    with pytest.raises(ValueError):
        select(modules="auth,auth")


def test_approved_admin_inventory_is_not_a_requirement_to_create_every_admin(cases):
    policy, data = cases
    observation = data["3.8"]
    observation["roles"] = [r for r in observation["roles"] if r["role"] != "tv2_audit"]
    assert (
        CONTROLS["3.8"].implementation().evaluate(observation, policy).status == "PASS"
    )


def test_source_bundle_is_deterministic_and_has_only_source():
    import io, zipfile
    from cis_lab.transport import source_bundle

    one = source_bundle()
    assert one == source_bundle()
    with zipfile.ZipFile(io.BytesIO(one)) as archive:
        assert "cis_lab/node_entry.py" in archive.namelist()
        assert all(
            name.endswith(".py")
            and not name.startswith("/")
            and ".." not in name.split("/")
            for name in archive.namelist()
        )


def test_local_attestation_detects_tampered_live_evidence(tmp_path, monkeypatch):
    from cis_lab.provenance import attest, verify

    monkeypatch.setattr(
        Path, "home", classmethod(lambda cls: tmp_path / "private-home")
    )
    run = tmp_path / "run"
    (run / "evidence").mkdir(parents=True)
    item = run / "evidence/cass-dev1-4.1.json"
    item.write_text('{"ok":true}')
    meta = {"source_mode": "ssh", "run_id": "SYNTHETIC-ATTESTATION-TEST"}
    attest(run, meta)
    verify(run, meta)
    item.write_text('{"ok":false}')
    with pytest.raises(ValueError, match="attestation"):
        verify(run, meta)


def test_audit_approval_signature_is_bound_to_exact_plan_and_signer(tmp_path):
    import subprocess
    from cis_lab.authorization import template, verify, NAMESPACE

    now = datetime.now(timezone.utc)
    raw = json.dumps(
        {"created_at_utc": (now - timedelta(minutes=1)).isoformat()}
    ).encode()
    approval = template(raw)
    approval.update(
        approved_by="test-reviewer",
        approved_at_utc=(now - timedelta(seconds=10)).isoformat(),
        expires_at_utc=(now + timedelta(minutes=3)).isoformat(),
        reason="ISOLATED TEST",
        test_only=False,
    )
    key = tmp_path / "reviewer"
    form = tmp_path / "approval.json"
    form.write_text(json.dumps(approval))
    subprocess.run(
        ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True
    )
    trust = tmp_path / "allowed_signers"
    trust.write_text("test-reviewer " + key.with_suffix(".pub").read_text())
    subprocess.run(
        ["ssh-keygen", "-Y", "sign", "-f", str(key), "-n", NAMESPACE, str(form)],
        check=True,
        capture_output=True,
    )
    sig = str(form) + ".sig"
    assert (
        verify(raw, form.read_bytes(), sig, trust, now)["approved_by"]
        == "test-reviewer"
    )
    with pytest.raises(ValueError):
        verify(raw + b" ", form.read_bytes(), sig, trust, now)
    changed = dict(approval, reason="ALTERED")
    with pytest.raises(ValueError, match="signature"):
        verify(raw, json.dumps(changed).encode(), sig, trust, now)


def test_access_plan_only_revokes_the_exact_excess_grant(cases):
    from controls.cis_3_3.remediation import plan
    from cis_lab.probes.cassandra import role_state_sha256

    policy, data = cases
    observation = data["3.3"]
    original = deepcopy(observation)
    grant = {
        "role": "app_reader",
        "permission": "MODIFY",
        "resource": "data/table/cis_demo/items",
    }
    observation["permissions"].append(grant)
    action = plan(observation, policy)
    assert action["grant"] == grant
    assert action["before_sha256"] == role_state_sha256(observation)
    assert action["after_sha256"] == role_state_sha256(original)
    assert observation["roles"] == original["roles"]


def test_confirmed_outdated_software_fails_instead_of_waiting_for_review(cases):
    policy, data = cases
    policy["platform"]["update_review"]["1.2"]["current"] = False
    assert (
        CONTROLS["1.2"].implementation().evaluate(data["1.2"], policy).status == "FAIL"
    )


def test_finalize_can_publish_a_new_summary_without_replacing_an_old_one(
    tmp_path, cases, monkeypatch
):
    _, out, _ = fixture_run(tmp_path, cases, monkeypatch, control="4.2")
    first = finalize(out)
    original = first.read_bytes()
    record_review(
        out,
        "4.2",
        "cass-dev1",
        "PASS",
        "SYNTHETIC",
        confirm=True,
        answers={"enabled": True, "context": True},
    )
    second = finalize(out, out / "review-summary-2")
    assert first.read_bytes() == original
    assert (
        next(r for r in json.loads(second.read_text()) if r["target"] == "cass-dev1")[
            "status"
        ]
        == "PASS"
    )


def test_preflight_reads_nodes_without_a_change_operation(tmp_path, monkeypatch):
    from cis_lab import preflight

    calls = []

    class Transport:
        def __init__(self, *args, **kwargs):
            pass

        def request(self, target, operation):
            calls.append((target, operation))
            return {
                "service": {"active": True},
                "metadata": {"machine_id": "SYNTHETIC"},
            }

    monkeypatch.setattr(preflight, "SSHTransport", Transport)
    status = main(
        [
            "preflight",
            "--inventory",
            str(ROOT / "inventories/dev.yml"),
            "--policy",
            str(ROOT / "policies/lab.yml"),
            "--out",
            str(tmp_path / "preflight.json"),
        ]
    )
    assert status == 0 and len(calls) == 3 and {op for _, op in calls} == {"preflight"}
