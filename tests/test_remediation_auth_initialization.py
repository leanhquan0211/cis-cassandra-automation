"""Fresh default clusters can enable auth without treating missing schema as existing roles."""

from contextlib import contextmanager
from copy import deepcopy
from types import SimpleNamespace
import pytest
from cis_lab import remediation_cql as cql
from cis_lab.executor import accepts_auth_schema_initialization
from cis_lab.remediation_support import RemediationInputError


def test_proven_absent_auth_schema_is_empty_only_with_auth_disabled(monkeypatch):
    queries = []

    class Client:
        def execute(self, query, **kwargs):
            queries.append(query)
            assert "system_schema.tables" in query
            return []

    @contextmanager
    def session(*args, **kwargs):
        yield Client()

    monkeypatch.setattr(cql, "session", session)
    monkeypatch.setattr(
        cql.probe,
        "endpoint_info",
        lambda client: {
            "host_id": "h1",
            "cluster_name": "Synthetic",
            "cassandra_version": "4.0.21",
        },
    )
    ctx = SimpleNamespace(
        request={"credentials": {}},
        variables={"ansible_host": "192.0.2.1"},
        config=lambda: {
            "authenticator": "AllowAllAuthenticator",
            "authorizer": "AllowAllAuthorizer",
        },
    )
    result = cql.snapshot(ctx)
    assert (
        result["roles"] == []
        and result["permissions"] == []
        and result["auth_schema_absent"]
    )
    ctx.config = lambda: {
        "authenticator": "PasswordAuthenticator",
        "authorizer": "AllowAllAuthorizer",
    }
    with pytest.raises(RemediationInputError):
        cql.snapshot(ctx)


def initialization_pair():
    before = {
        "machine_id": "m1",
        "service": "pid1",
        "protected": {"linux": {}, "roles": {}, "files": {}},
        "roles_sha256": "old",
        "role_state": {
            "auth_schema_absent": True,
            "roles": [],
            "permissions": [],
            "host_id": "h1",
            "cluster_name": "Synthetic",
            "cassandra_version": "4.0.21",
        },
    }
    after = deepcopy(before)
    after["roles_sha256"] = "new"
    after["role_state"].update(
        auth_schema_absent=False,
        roles=[
            {
                "role": "cassandra",
                "is_superuser": True,
                "can_login": True,
                "member_of": [],
            }
        ],
    )
    return before, after


def test_only_cassandras_default_schema_initialization_is_allowed():
    before, after = initialization_pair()
    assert accepts_auth_schema_initialization(before, after)
    after["role_state"]["roles"].append(
        {"role": "unexpected", "is_superuser": True, "can_login": True, "member_of": []}
    )
    assert not accepts_auth_schema_initialization(before, after)


def test_schema_initialization_never_masks_host_or_access_drift():
    before, after = initialization_pair()
    after["role_state"]["host_id"] = "other-host"
    assert not accepts_auth_schema_initialization(before, after)
    before, after = initialization_pair()
    after["protected"]["roles"] = {"tv2_audit": {"changed": True}}
    assert not accepts_auth_schema_initialization(before, after)
