"""Synthetic complete-cluster observations. Never approves a live lab."""
import copy
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def full_policy():
    policy = yaml.safe_load((ROOT / "policies/lab.yml").read_text())
    now = datetime.now(timezone.utc)
    policy.update(approved_by="FIXTURE ONLY", approved_at=(now - timedelta(days=1)).isoformat(),
                  review_due=(now + timedelta(days=7)).date().isoformat())
    policy["platform"] = yaml.safe_load((ROOT / "bootstrap/fixture-policy.yml").read_text())["platform"]
    policy["access"]["datacenter_probe"] = {"role": "app_reader", "allowed_datacenter": "DC1", "denied_datacenter": "DC2"}
    return policy


@pytest.fixture
def full_fixture(full_policy):
    names = ("cass-dev1", "cass-dev2", "cass-int3")
    ids = ["host-" + name for name in names]
    roles = [{k: copy.deepcopy(r[k]) for k in ("role", "is_superuser", "can_login", "member_of")}
             for r in full_policy["access"]["approved_roles"]]
    permissions = [dict(g, role=r["role"]) for r in full_policy["access"]["approved_roles"] for g in r["permissions"]]
    shared = {"complete": True, "roles": roles, "permissions": permissions, "cluster_name": "Test Cluster",
              "cluster_hosts": ids, "host_id": ids[0], "cassandra_version": "4.0.19", "evidence": "FIXTURE roles"}
    dcs = {name: {"service_active": True, "config_loaded": True, "authenticator": "PasswordAuthenticator",
                 "network_authorizer": "CassandraNetworkAuthorizer", "cluster_hosts": ids, "host_id": ids[i],
                 "probe_role": "app_reader", "datacenter": "DC2" if i == 2 else "DC1",
                 "probe_status": "DATACENTER_DENIED" if i == 2 else "ALLOWED"} for i, name in enumerate(names)}
    nodes = {}
    for i, name in enumerate(names):
        facts = json.loads((ROOT / "checks/platform/fixtures/good.json").read_text())["nodes"]["cass-dev1"]
        ip = "192.168.56." + str(11 + i)
        network = {"complete": True, "service_active": True, "config_loaded": True,
                   "config": {"listen_address": ip, "rpc_address": ip, "storage_port": 7000, "native_transport_port": 9042},
                   "sockets": [{"address": ip, "port": 7000}, {"address": ip, "port": 9042}], "evidence": "FIXTURE network"}
        audit = copy.deepcopy(full_policy["observability_tls"]["audit"])
        audit["logger"] = {"class_name": "BinAuditLogger"}
        settings = {"service_active": True, "config_loaded": True, "config": {
            "authenticator": "PasswordAuthenticator", "authorizer": "CassandraAuthorizer", "role_manager": "CassandraRoleManager",
            "audit_logging_options": audit,
            "server_encryption_options": {"internode_encryption": "all", "optional": False, "require_client_auth": True, "require_endpoint_verification": True, "accepted_protocols": ["TLSv1.2"]},
            "client_encryption_options": {"enabled": True, "optional": False, "require_client_auth": True, "accepted_protocols": ["TLSv1.2"]}}}
        facts["assessment"] = {"settings": settings, "roles": dict(shared, host_id=ids[i]),
                               "default_password": {"known_login_succeeded": True, "default_login": "AUTH_FAILED"},
                               "logging": {"levels": {"ROOT": "INFO"}, "configured_root": "INFO"},
                               "audit_event": {"event_verified": True},
                               "tls_peers": {"complete": True, "checks": [{"target": n, "verified": True, "version": "TLSv1.2"}
                                                                            for n in names if n != name]},
                               "client_tls": {"tls_login_verified": True, "plaintext_status": "REJECTED"}}
        facts["access_snapshot"] = {"roles": copy.deepcopy(shared), "network": network, "datacenter": copy.deepcopy(dcs)}
        nodes[name] = facts
    return {"nodes": nodes}
