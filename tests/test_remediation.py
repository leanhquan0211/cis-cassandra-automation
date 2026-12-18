"""Remediation contracts and real sandbox writes. Never changes the cloud lab."""

from copy import deepcopy
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
import hashlib, io, json, tarfile
import pytest, yaml
from test_controls_v2 import cases, fixture_run
from cis_lab.registry import CONTROLS
from cis_lab.remediation_support import (
    options,
    load_inputs,
    RemediationInputError,
    sha_object,
)


def private_document():
    file = lambda name: {"path": "/private/" + name, "sha256": "a" * 64}
    material = {
        "certificate": file("node.crt"),
        "private_key": file("node.key"),
        "ca_certificate": file("ca.crt"),
        "store_password_secret": "store",
    }
    return {
        "schema_version": "1.0",
        "secrets": {
            "store": "SYNTHETIC-STORE-SECRET-ONLY",
            "admin": "SYNTHETIC-ADMIN-SECRET-ONLY",
            "vendor": "SYNTHETIC-VENDOR-SECRET-ONLY",
        },
        "controls": {
            "1.1": {"uid": 998, "gid": 998},
            "1.5": {"uid": 998, "gid": 998},
            "1.2": {
                "artifact": {
                    "url": "https://example.test/java.tar.gz",
                    "sha256": "b" * 64,
                }
            },
            "1.4": {
                "artifact": {
                    "url": "https://example.test/cassandra.tar.gz",
                    "sha256": "c" * 64,
                }
            },
            "3.1": {"replacement_admin": "lab_dba", "password_secret": "admin"},
            "3.2": {
                "administrator": "lab_dba",
                "administrator_password_secret": "admin",
                "password_secret": "vendor",
            },
            "5.1": material,
            "5.2": deepcopy(material),
        },
    }


def failing(data, cid):
    if cid == "1.1":
        data[cid] = {"exists": False}
    elif cid in {"1.2", "1.4"}:
        data[cid]["version"] = "1.8.0_472" if cid == "1.2" else "4.0.19"
    elif cid == "1.3":
        data[cid]["ubuntu_packages"]["versions"]["python3.10"] = "3.10.12-1~22.04.1"
    elif cid == "1.5":
        data[cid]["service"]["uid"] = 0
    elif cid == "1.6":
        data[cid]["synchronized"] = False
    elif cid == "2.1":
        data[cid]["authenticator"] = "AllowAllAuthenticator"
    elif cid == "2.2":
        data[cid]["authorizer"] = "AllowAllAuthorizer"
    elif cid == "3.1":
        next(r for r in data[cid]["roles"] if r["role"] == "cassandra")[
            "is_superuser"
        ] = True
    elif cid == "3.2":
        data[cid]["default_login"] = "ACCEPTED"
    elif cid == "3.3":
        data[cid]["permissions"].append(
            {
                "role": "app_reader",
                "resource": "data/table/cis_demo/items",
                "permission": "MODIFY",
            }
        )
    elif cid == "3.4":
        data[cid]["privileges"]["service"]["uid"] = 0
    elif cid == "3.5":
        data[cid]["config"]["listen_address"] = "0.0.0.0"
    elif cid == "3.6":
        data[cid]["network_authorizer"] = "AllowAllNetworkAuthorizer"
    elif cid == "3.7":
        next(r for r in data[cid]["roles"] if r["role"] == "app_reader")[
            "member_of"
        ].append("writer_role")
    elif cid == "3.8":
        next(r for r in data[cid]["roles"] if r["role"] == "app_reader")[
            "is_superuser"
        ] = True
    elif cid == "4.1":
        data[cid]["levels"]["ROOT"] = "OFF"
    elif cid == "4.2":
        data[cid]["enabled"] = False
    elif cid == "5.1":
        data[cid]["internode_encryption"] = "none"
    elif cid == "5.2":
        data[cid]["enabled"] = False


@pytest.mark.parametrize("cid", list(CONTROLS))
def test_every_control_has_an_executable_plan_and_prepare(cid, cases, tmp_path):
    policy, data = cases
    failing(data, cid)
    document = private_document()
    inp = options(document, cid, "cass-dev1", {"ansible_host": "192.168.56.11"})
    module = CONTROLS[cid].implementation("remediation")
    assert module.CAPABILITY["supported"] is True
    parameters = module.plan(data[cid], policy, inp)
    assert isinstance(parameters, dict) and parameters
    serialized = json.dumps(parameters)
    assert not any(secret in serialized for secret in document["secrets"].values())
    path = tmp_path / "logback.xml"
    path.write_text('<configuration><root level="OFF"/></configuration>')
    ctx = SimpleNamespace(
        logback_path=lambda: path,
        config=lambda: {"audit_logging_options": {"enabled": False}},
    )
    result = (
        module.prepare(ctx, parameters)
        if cid in {"4.1", "4.2"}
        else module.prepare(ctx, parameters, inp)
    )
    assert result


def test_private_inputs_and_secrets_are_not_embedded_in_a_plan(
    tmp_path, cases, monkeypatch
):
    def mutate(nodes):
        for node in nodes.values():
            node["observations"]["3.2"]["data"]["default_login"] = "ACCEPTED"

    _, out, _ = fixture_run(tmp_path, cases, monkeypatch, control="3.2", mutate=mutate)
    document = private_document()
    path = tmp_path / "private.json"
    path.write_text(json.dumps(document))
    path.chmod(0o600)
    from cis_lab.planning import build_plan

    plan = build_plan(out, tmp_path / "plan.json", remediation_inputs=path)
    assert len(plan["actions"]) == 1 and not plan["blocked"]
    assert plan["engine"] == "general" and plan["test_only"]
    assert (
        plan["remediation_inputs"]["sha256"]
        == hashlib.sha256(path.read_bytes()).hexdigest()
    )
    assert not any(value in json.dumps(plan) for value in document["secrets"].values())


def test_missing_secret_is_a_blocked_plan_not_fake_remediation(
    tmp_path, cases, monkeypatch
):
    def mutate(nodes):
        for node in nodes.values():
            node["observations"]["3.2"]["data"]["default_login"] = "ACCEPTED"

    _, out, _ = fixture_run(tmp_path, cases, monkeypatch, control="3.2", mutate=mutate)
    from cis_lab.planning import build_plan

    plan = build_plan(out, tmp_path / "plan.json")
    assert not plan["actions"] and plan["blocked"]


def test_review_pending_does_not_generate_configuration_changes(
    tmp_path, cases, monkeypatch
):
    _, out, _ = fixture_run(tmp_path, cases, monkeypatch, control="4.2")
    from cis_lab.planning import build_plan

    plan = build_plan(out, tmp_path / "plan.json")
    assert not plan["actions"] and not plan["blocked"]


@pytest.mark.parametrize("cid", ["3.1", "3.3", "3.7", "3.8"])
def test_member_role_never_becomes_a_cleanup_target(cid, cases):
    policy, data = cases
    if cid in {"3.1", "3.8"}:
        policy["auth"]["approved_superusers"].remove("tv2_audit")
    elif cid == "3.3":
        policy["access"]["approved_roles"] = [
            r for r in policy["access"]["approved_roles"] if r["role"] != "tv2_audit"
        ]
    else:
        next(r for r in policy["access"]["approved_roles"] if r["role"] == "tv2_audit")[
            "can_login"
        ] = False
    with pytest.raises(RemediationInputError):
        CONTROLS[cid].implementation("remediation").plan(
            data[cid], policy, options(private_document(), cid)
        )


def test_access_cleanup_handles_roles_memberships_and_multiple_permissions(cases):
    policy, data = cases
    observed = data["3.3"]
    observed["roles"].append(
        {
            "role": "unnecessary",
            "is_superuser": False,
            "can_login": True,
            "member_of": [],
        }
    )
    reader = next(r for r in observed["roles"] if r["role"] == "app_reader")
    reader["member_of"].append("writer_role")
    observed["permissions"] += [
        {
            "role": "reader_role",
            "resource": "data/table/cis_demo/items",
            "permission": "MODIFY",
        },
        {
            "role": "reader_role",
            "resource": "data/table/cis_demo/items",
            "permission": "ALTER",
        },
    ]
    plan = CONTROLS["3.3"].implementation("remediation").plan(observed, policy)
    assert {"drop", "membership", "permission"} <= set(
        o["operation"] for o in plan["operations"]
    )
    assert sum(o["operation"] == "permission" for o in plan["operations"]) == 2
    assert all(
        o["role"] not in {"lab_dba", "tv1_audit", "tv2_audit", "tv3_audit"}
        for o in plan["operations"]
    )


@pytest.mark.parametrize("target", ["../../escape", "/etc/shadow"])
def test_release_archive_rejects_path_escape(tmp_path, target):
    from cis_lab.remediation_platform import extract_release

    archive = tmp_path / "release.tar"
    with tarfile.open(archive, "w") as out:
        entry = tarfile.TarInfo(target)
        entry.size = 1
        out.addfile(entry, io.BytesIO(b"x"))
    with pytest.raises(RemediationInputError):
        extract_release(archive, tmp_path / "stage")


def test_release_archive_accepts_internal_vendor_symlinks(tmp_path):
    from cis_lab.remediation_platform import extract_release

    archive = tmp_path / "release.tar"
    with tarfile.open(archive, "w") as out:
        entry = tarfile.TarInfo("jdk/lib.so")
        entry.size = 1
        out.addfile(entry, io.BytesIO(b"x"))
        link = tarfile.TarInfo("jdk/server/lib.so")
        link.type = tarfile.SYMTYPE
        link.linkname = "../lib.so"
        out.addfile(link)
    release = extract_release(archive, tmp_path / "stage")
    assert (release / "server/lib.so").read_bytes() == b"x"


@pytest.mark.parametrize(
    "cid,initial,updates",
    [
        (
            "2.1",
            "authenticator: AllowAllAuthenticator\nauthorizer: CassandraAuthorizer",
            {"authenticator": "PasswordAuthenticator"},
        ),
        (
            "2.2",
            "authenticator: org.apache.cassandra.auth.PasswordAuthenticator\nauthorizer: AllowAllAuthorizer",
            {"authorizer": "CassandraAuthorizer"},
        ),
    ],
)
def test_general_yaml_executor_changes_real_file_and_preserves_other_security(
    tmp_path, monkeypatch, cid, initial, updates
):
    from cis_lab import remediation_runtime as runtime
    from test_control_operations_v2 import Context

    ctx = Context(tmp_path)
    ctx.group = "cassandra"
    ctx.user = "cassandra"
    ctx.yaml.write_text(
        initial + "\nserver_encryption_options:\n  internode_encryption: all\n"
    )
    monkeypatch.setattr(runtime, "BASE", tmp_path / "transactions")
    monkeypatch.setattr(runtime, "YAML", ctx.yaml)

    def inspect(ctx):
        return {
            **ctx.metadata(),
            "runtime_levels": ctx.levels,
            "protected": {"linux": {}, "files": {}, "roles": {}},
            "role_state": {
                "roles": [],
                "permissions": [],
                "cluster_name": "SyntheticCluster",
            },
        }

    monkeypatch.setattr(runtime, "inspect", inspect)
    commands = []

    def run(self, argv, **kwargs):
        commands.append(argv)
        if argv[:2] == ["systemctl", "stop"]:
            return ""
        if argv[:2] == ["systemctl", "start"]:
            ctx.pid += 1
        return ""

    monkeypatch.setattr(runtime.Transaction, "run", run)
    request = {
        "transaction": "a" * 32,
        "plan_id": "b" * 32,
        "signed_approval_verified": True,
        "approval_expires_at_utc": "2099-01-01T00:00:00Z",
        "actions": [
            {
                "control_id": cid,
                "parameters": updates,
            }
        ],
        "expected": inspect(ctx),
        "policy": {},
        "remediation_inputs": {},
    }
    result = runtime.perform(request, ctx)
    actual = yaml.safe_load(ctx.yaml.read_text())
    assert all(actual[key] == value for key, value in updates.items())
    assert actual["server_encryption_options"] == {"internode_encryption": "all"}
    assert result["protected_access_preserved"] and not result["recovery_used"]
    assert ["systemctl", "stop", "cassandra"] in commands and [
        "systemctl",
        "start",
        "cassandra",
    ] in commands


def test_role_sql_quotes_literals_and_rejects_raw_identifiers():
    from cis_lab.remediation_cql import literal, quoted

    assert literal("valid'password") == "'valid''password'"
    with pytest.raises(RemediationInputError):
        quoted("role; DROP ROLE lab_dba")


def test_identity_backend_checks_uid_collision_before_commands(monkeypatch):
    from cis_lab import remediation_platform as platform

    monkeypatch.setattr(
        platform.pwd, "getpwnam", lambda user: (_ for _ in ()).throw(KeyError())
    )
    monkeypatch.setattr(
        platform.pwd, "getpwuid", lambda uid: SimpleNamespace(pw_name="someone_else")
    )
    tx = SimpleNamespace(
        run=lambda *a, **k: pytest.fail("No mutation on UID collision")
    )
    with pytest.raises(ValueError):
        platform.identity(
            tx, {"user": "cassandra", "group": "cassandra", "uid": 998, "gid": 998}
        )


def test_duplicate_private_input_keys_rejected(tmp_path):
    path = tmp_path / "inputs.json"
    path.write_text('{"schema_version":"1.0","controls":{},"controls":{}}')
    path.chmod(0o600)
    with pytest.raises(RemediationInputError):
        load_inputs(path)


def test_data_permission_never_authorizes_role_administration():
    from cis_lab.control_utils import resource_contains

    assert not resource_contains("data/all", "roles/tv2_audit")
    assert resource_contains("roles/all", "roles/app_reader")


def test_service_identity_cannot_reuse_a_members_private_group(cases):
    from cis_lab.remediation_support import service_identity

    policy, _ = cases
    policy["platform"]["dedicated_group"] = "tv2"
    with pytest.raises(RemediationInputError):
        service_identity(policy)
