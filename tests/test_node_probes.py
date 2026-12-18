"""Collector boundaries: classify TLS/transport accurately and never emit secrets."""

import json
from types import SimpleNamespace
from unittest.mock import patch
import pytest
from cis_lab.transport import SSHTransport, TransportError
from cis_lab.inputs import load_credentials


def test_collector_respects_inventory_without_shell_or_key_discovery():
    inventory = {
        "all": {
            "vars": {
                "ansible_user": "audit",
                "ansible_port": 2222,
                "ansible_ssh_private_key_file": "/private/key",
            },
            "children": {
                "cassandra_nodes": {"hosts": {"node": {"ansible_host": "192.0.2.1"}}}
            },
        }
    }
    nodes = {
        "node": {
            **inventory["all"]["vars"],
            **inventory["all"]["children"]["cassandra_nodes"]["hosts"]["node"],
        }
    }
    with patch(
        "cis_lab.transport.subprocess.run",
        return_value=SimpleNamespace(returncode=0, stdout='{"ok":true,"data":{}}'),
    ) as run:
        SSHTransport(nodes, become=True).request("node", operation="inspect")
    args = run.call_args.args[0]
    assert (
        "-l" in args and "audit" in args and "2222" in args and "/private/key" in args
    )
    assert "StrictHostKeyChecking=yes" in args and not run.call_args.kwargs.get("shell")
    assert args[-2] == "192.0.2.1"


def test_credentials_reject_tls_bypass_options(tmp_path):
    path = tmp_path / "credentials.json"
    path.write_text(
        json.dumps(
            {"username": "audit", "password": "synthetic", "tls": {"insecure": True}}
        )
    )
    path.chmod(0o600)
    with pytest.raises(ValueError):
        load_credentials(path)


def test_malformed_node_observation_is_not_accepted():
    nodes = {"node": {"ansible_user": "audit", "ansible_host": "192.0.2.1"}}
    with patch(
        "cis_lab.transport.subprocess.run",
        return_value=SimpleNamespace(returncode=0, stdout='{"ok":true,"data":[]}'),
    ):
        with pytest.raises(TransportError):
            SSHTransport(nodes).request("node", controls=["4.1"])
