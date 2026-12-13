"""Exercise the actual bootstrap CQL probe against a discovered three-host cluster."""
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import pytest
import yaml


TOPOLOGY = {"192.168.56.11": "DC1", "192.168.56.12": "DC1", "192.168.56.13": "DC2"}


def run_probe(monkeypatch, target, wrong_address=False, unavailable=False):
    playbook = Path(__file__).resolve().parents[1] / "ansible/cluster-verify.yml"
    tasks = yaml.safe_load(playbook.read_text())[0]["tasks"]
    task = next(t for t in tasks if t["name"].startswith("Read local Cassandra identity"))
    code = task["ansible.builtin.command"]["argv"][2]
    state = {"shutdown": False, "queries": []}

    class RoundRobinPolicy:
        pass

    class WhiteListRoundRobinPolicy:
        def __init__(self, hosts):
            self.hosts = hosts

    class Session:
        def __init__(self, pinned):
            self.pinned = pinned

        def execute(self, query):
            state["queries"].append(query)
            # Contact points do not restrict normal round-robin query routing.
            coordinator = target if self.pinned else next(ip for ip in TOPOLOGY if ip != target)
            if "system.local" in query:
                row = SimpleNamespace(cluster_name="CISLab", release_version="4.0.19",
                                      data_center=TOPOLOGY[coordinator], rack="RACK1",
                                      rpc_address="192.0.2.1" if wrong_address else coordinator)
                return SimpleNamespace(one=lambda: row)
            return [SimpleNamespace(peer=ip, data_center=dc, rack="RACK1")
                    for ip, dc in TOPOLOGY.items() if ip != coordinator]

    class Cluster:
        def __init__(self, contacts, load_balancing_policy, connect_timeout):
            assert contacts == [target]
            self.pinned = (isinstance(load_balancing_policy, WhiteListRoundRobinPolicy)
                           and load_balancing_policy.hosts == [target])

        def connect(self):
            if unavailable:
                raise ConnectionError("requested endpoint unavailable")
            return Session(self.pinned)

        def shutdown(self):
            state["shutdown"] = True

    cassandra = ModuleType("cassandra")
    cluster_module = ModuleType("cassandra.cluster")
    cluster_module.Cluster = Cluster
    policies = ModuleType("cassandra.policies")
    policies.RoundRobinPolicy = RoundRobinPolicy
    policies.WhiteListRoundRobinPolicy = WhiteListRoundRobinPolicy
    for name, module in (("cassandra", cassandra), ("cassandra.cluster", cluster_module),
                         ("cassandra.policies", policies)):
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.setattr(sys, "argv", ["probe", target])
    try:
        exec(compile(code, str(playbook), "exec"), {})
    finally:
        assert state["shutdown"]
    return state


@pytest.mark.parametrize("target", TOPOLOGY)
def test_local_and_peers_are_read_from_the_requested_endpoint(monkeypatch, capsys, target):
    run_probe(monkeypatch, target)
    result = json.loads(capsys.readouterr().out)
    assert result["address"] == target
    assert result["dc"] == TOPOLOGY[target]
    assert set(result["peers"]) == set(TOPOLOGY) - {target}


def test_wrong_endpoint_identity_is_rejected(monkeypatch):
    with pytest.raises(RuntimeError, match="endpoint identity"):
        run_probe(monkeypatch, "192.168.56.11", wrong_address=True)


def test_unavailable_target_is_not_replaced_by_a_healthy_peer(monkeypatch):
    with pytest.raises(ConnectionError, match="endpoint unavailable"):
        run_probe(monkeypatch, "192.168.56.11", unavailable=True)
