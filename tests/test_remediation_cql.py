"""Execute CQL remediation against a stateful three-endpoint model, no DB changes."""

from contextlib import contextmanager
from copy import deepcopy
from types import SimpleNamespace
import re
import pytest
from cis_lab import remediation_cql as cql
from cis_lab.remediation_support import RemediationInputError


@pytest.fixture
def cluster(monkeypatch):
    peers = ["192.0.2.1", "192.0.2.2", "192.0.2.3"]
    state = {
        "roles": {
            "cassandra": {
                "role": "cassandra",
                "is_superuser": True,
                "can_login": True,
                "member_of": [],
            }
        },
        "passwords": {"cassandra": "old"},
        "permissions": [],
        "queries": [],
        "verified": set(),
        "unavailable": None,
    }
    ctx = SimpleNamespace(
        request={
            "expected_cluster": "SyntheticCluster",
            "credentials": {"username": "cassandra", "password": "old"},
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
        def __init__(self, login, host):
            self.login = login
            self.host = host

        def execute(self, query, timeout=15):
            state["queries"].append((self.login["username"], query))
            if query.startswith("SELECT role, is_superuser, can_login FROM"):
                if self.login["username"] == "lab_dba":
                    state["verified"].add(self.host)
                return list(deepcopy(state["roles"]).values())
            name = re.search(r'"([A-Za-z_][A-Za-z0-9_]*)"', query)
            name = name[1] if name else None
            if query.startswith("CREATE ROLE"):
                state["roles"][name] = {
                    "role": name,
                    "is_superuser": True,
                    "can_login": True,
                    "member_of": [],
                }
                state["passwords"][name] = re.search(r"PASSWORD = '([^']+)'", query)[1]
            elif query.startswith("GRANT ALL PERMISSIONS"):
                pass
            elif query.startswith("ALTER ROLE"):
                if "SUPERUSER = false" in query:
                    if name == "cassandra":
                        assert state["verified"] == set(
                            peers
                        ), "All endpoints must verify the new admin before demotion"
                    state["roles"][name]["is_superuser"] = False
                elif "LOGIN = false" in query:
                    state["roles"][name]["can_login"] = False
                elif "PASSWORD =" in query:
                    state["passwords"][name] = re.search(
                        r"PASSWORD = '([^']+)'", query
                    )[1]
            elif query.startswith("DROP ROLE"):
                state["roles"].pop(name)
            elif query.startswith("REVOKE"):
                names = re.findall(r'"([A-Za-z_][A-Za-z0-9_]*)"', query)
                if " ON " not in query:
                    parent, child = names
                    if parent in state["roles"][child]["member_of"]:
                        state["roles"][child]["member_of"].remove(parent)
                else:
                    permission = query.split()[1]
                    resource = "data/table/" + names[0] + "/" + names[1]
                    role = names[-1]
                    state["permissions"] = [
                        p
                        for p in state["permissions"]
                        if p
                        != {
                            "role": role,
                            "resource": resource,
                            "permission": permission,
                        }
                    ]
            else:
                raise AssertionError(query)
            return []

    @contextmanager
    def session(context, login=None, host=None):
        login = login or context.request["credentials"]
        host = host or peers[0]
        if state["unavailable"] == (login["username"], host):
            raise RuntimeError("SYNTHETIC ENDPOINT FAILURE")
        if state["passwords"].get(login["username"]) != login["password"]:
            raise RuntimeError("SYNTHETIC AUTH FAILURE")
        yield Client(login, host)

    monkeypatch.setattr(cql, "session", session)
    monkeypatch.setattr(
        cql,
        "snapshot",
        lambda context: {
            "complete": True,
            "host_id": "synthetic-host",
            "cluster_name": "SyntheticCluster",
            "cassandra_version": "4.0.21",
            "roles": list(deepcopy(state["roles"]).values()),
            "permissions": deepcopy(state["permissions"]),
        },
    )
    monkeypatch.setattr(
        cql.probe,
        "endpoint_info",
        lambda client: {"host_id": client.host, "cluster_name": "SyntheticCluster"},
    )
    events = []
    tx = SimpleNamespace(
        ctx=ctx,
        inputs={
            "secrets": {
                "admin": "SYNTHETIC-ADMIN-SECRET-ONLY",
                "vendor": "SYNTHETIC-NEW-VENDOR-SECRET",
            }
        },
        next_credentials=None,
        record=lambda event, **values: events.append((event, values)),
    )
    return state, tx, peers, events


def admin_plan():
    return {
        "operations": [
            {
                "operation": "ensure_admin",
                "role": "lab_dba",
                "password_secret": "admin",
            },
            {"operation": "superuser", "role": "cassandra", "value": False},
        ]
    }


def test_default_admin_replaced_only_after_all_endpoints_verified(cluster):
    state, tx, peers, events = cluster
    cql.execute(tx, admin_plan())
    assert state["roles"]["cassandra"]["is_superuser"] is False
    assert state["roles"]["lab_dba"]["is_superuser"] is True
    assert state["verified"] == set(peers)
    assert tx.ctx.request["credentials"]["username"] == "lab_dba"
    assert tx.next_credentials == {"username": "lab_dba", "password_secret": "admin"}
    assert "SYNTHETIC-ADMIN-SECRET-ONLY" not in str(events)


def test_third_endpoint_failure_keeps_default_superuser(cluster, monkeypatch):
    state, tx, peers, events = cluster
    state["unavailable"] = ("lab_dba", peers[2])
    ticks = iter([0, 60])
    monkeypatch.setattr(cql.time, "monotonic", lambda: next(ticks))
    with pytest.raises(RuntimeError, match="REPLACEMENT"):
        cql.execute(tx, admin_plan())
    assert state["roles"]["cassandra"]["is_superuser"] is True
    assert not any(query.startswith("ALTER ROLE") for _, query in state["queries"])


def test_existing_member_admin_password_is_never_reset(cluster, monkeypatch):
    state, tx, peers, events = cluster
    state["roles"]["lab_dba"] = {
        "role": "lab_dba",
        "is_superuser": True,
        "can_login": True,
        "member_of": [],
    }
    state["passwords"]["lab_dba"] = "Existing private password"
    ticks = iter([0, 60])
    monkeypatch.setattr(cql.time, "monotonic", lambda: next(ticks))
    with pytest.raises(RuntimeError):
        cql.execute(tx, admin_plan())
    assert state["passwords"]["lab_dba"] == "Existing private password"
    assert state["roles"]["cassandra"]["is_superuser"] is True
    assert not any("PASSWORD =" in query for _, query in state["queries"])


def test_vendor_password_rotates_using_verified_replacement(cluster):
    state, tx, peers, events = cluster
    cql.execute(tx, admin_plan())
    cql.execute(
        tx,
        {
            "administrator": "lab_dba",
            "administrator_password_secret": "admin",
            "operations": [
                {
                    "operation": "password",
                    "role": "cassandra",
                    "password_secret": "vendor",
                }
            ],
        },
    )
    assert state["passwords"]["cassandra"] == "SYNTHETIC-NEW-VENDOR-SECRET"
    assert state["passwords"]["lab_dba"] == "SYNTHETIC-ADMIN-SECRET-ONLY"
    assert state["roles"]["cassandra"]["is_superuser"] is False


def test_protected_member_change_is_refused_even_with_a_forged_operation(cluster):
    state, tx, peers, events = cluster
    cql.execute(tx, admin_plan())
    state["roles"]["tv2_audit"] = {
        "role": "tv2_audit",
        "is_superuser": True,
        "can_login": True,
        "member_of": [],
    }
    before = len(state["queries"])
    with pytest.raises(RemediationInputError):
        cql.execute(tx, {"operations": [{"operation": "drop", "role": "tv2_audit"}]})
    assert "tv2_audit" in state["roles"]
    assert not any(query.startswith("DROP") for _, query in state["queries"][before:])


def test_multiple_cql_cleanup_operations_change_the_modeled_database(cluster):
    from controls.cis_3_3.remediation import plan
    from datetime import datetime, timedelta, timezone

    state, tx, peers, events = cluster
    cql.execute(tx, admin_plan())
    state["roles"].update(
        {
            "app_reader": {
                "role": "app_reader",
                "is_superuser": False,
                "can_login": True,
                "member_of": ["reader_role", "writer_role"],
            },
            "reader_role": {
                "role": "reader_role",
                "is_superuser": False,
                "can_login": False,
                "member_of": [],
            },
            "writer_role": {
                "role": "writer_role",
                "is_superuser": False,
                "can_login": False,
                "member_of": [],
            },
            "unnecessary": {
                "role": "unnecessary",
                "is_superuser": False,
                "can_login": True,
                "member_of": [],
            },
        }
    )
    state["permissions"] = [
        {
            "role": "reader_role",
            "resource": "data/table/cis_demo/items",
            "permission": "MODIFY",
        }
    ]
    now = datetime.now(timezone.utc)
    approved = [deepcopy(r) for n, r in state["roles"].items() if n != "unnecessary"]
    next(r for r in approved if r["role"] == "app_reader")["member_of"] = [
        "reader_role"
    ]
    next(r for r in approved if r["role"] == "cassandra")["can_login"] = False
    for role in approved:
        role["permissions"] = []
    policy = {
        "approved_by": "SYNTHETIC",
        "approved_at": (now - timedelta(minutes=1)).isoformat(),
        "review_due": (now + timedelta(days=1)).date().isoformat(),
        "auth": {"approved_superusers": ["lab_dba"]},
        "access": {"closed_world_permissions": True, "approved_roles": approved},
    }
    operation = plan(cql.snapshot(tx.ctx), policy)
    cql.execute(tx, operation)
    assert "unnecessary" not in state["roles"]
    assert state["roles"]["app_reader"]["member_of"] == ["reader_role"]
    assert (
        state["roles"]["cassandra"]["can_login"] is False and not state["permissions"]
    )
