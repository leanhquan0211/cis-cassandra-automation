"""Collector boundaries: classify TLS/transport accurately and never emit secrets."""
from contextlib import contextmanager
import json
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
import ssl
import pytest
from checks.access import remote_probe as probe
from checks.access.collector import SSHCollector, CollectionError, load_credentials


def test_settings_masks_nested_passwords_before_output():
    config = {"server_encryption_options": {"keystore_password": "sensitive-fixture", "internode_encryption": "all"}}
    observed = probe.settings({}, config, {"config_loaded": True})
    assert "sensitive-fixture" not in json.dumps(observed)


def test_tls_peers_requires_ca_and_hostname_verification():
    context = MagicMock(spec=ssl.SSLContext)
    context.wrap_socket.return_value.__enter__.return_value.version.return_value = "TLSv1.2"
    request = {"internode_tls": {"ca_file": "/private/ca.crt", "cert_file": "/private/node.crt", "key_file": "/private/node.key"},
               "peers": [{"target": "node2", "host": "192.0.2.2", "port": 7000, "server_name": "node2"}]}
    with patch.object(probe.ssl, "create_default_context", return_value=context) as make, \
            patch.object(probe.socket, "create_connection"):
        observed = probe.tls_peers(request, {}, {})
    make.assert_called_once_with(cafile="/private/ca.crt")
    assert context.minimum_version == ssl.TLSVersion.TLSv1_2
    assert context.wrap_socket.call_args.kwargs["server_hostname"] == "node2"
    assert observed["complete"] is True


def test_missing_peer_material_is_incomplete():
    assert probe.tls_peers({}, {}, {})["complete"] is False


def test_audit_viewer_uses_distribution_tools_path_and_fresh_marker():
    @contextmanager
    def session(*args):
        yield SimpleNamespace(execute=lambda query, **kwargs: [])

    def viewer(argv, **kwargs):
        assert argv[0] == "/opt/cassandra/tools/bin/auditlogviewer"
        # Viewer output remains private; only a matching fresh marker is returned.
        kwargs["stdout"].write("LIST_ROLES operation: LIST ROLES /* cis-audit-fresh */\n")
        return SimpleNamespace(returncode=0)

    config = {"audit_logging_options": {"enabled": True, "logger": {"class_name": "BinAuditLogger"}}}
    with patch.object(probe, "cql_session", session), patch.object(probe.uuid, "uuid4", return_value=SimpleNamespace(hex="fresh")), \
            patch.object(probe.subprocess, "run", side_effect=viewer):
        result = probe.audit_event({}, config, {})
    assert result["event_verified"] is True


def test_audit_viewer_failure_is_not_treated_as_verified():
    @contextmanager
    def session(*args):
        yield SimpleNamespace(execute=lambda query, **kwargs: [])

    config = {"audit_logging_options": {"enabled": True, "logger": {"class_name": "BinAuditLogger"}}}
    with patch.object(probe, "cql_session", session), patch.object(probe.subprocess, "run", side_effect=FileNotFoundError):
        with pytest.raises(FileNotFoundError):
            probe.audit_event({}, config, {})


@pytest.mark.parametrize("reply,expected", [(b"", "REJECTED"), (b"\x84\x00", "ACCEPTED")])
def test_plaintext_test_uses_native_options_and_requires_tls_login(reply, expected):
    @contextmanager
    def session(*args):
        yield object()
    sock = MagicMock()
    sock.__enter__.return_value = sock
    sock.recv.return_value = reply
    with patch.object(probe, "cql_session", session), patch.object(probe, "endpoint_info", return_value={"host_id": "one"}), \
            patch.object(probe.socket, "create_connection", return_value=sock):
        result = probe.client_tls({"host": "192.0.2.1"}, {"client_encryption_options": {"enabled": True}}, {})
    sock.sendall.assert_called_once_with(bytes.fromhex("040000000500000000"))
    assert result["tls_login_verified"] is True and result["plaintext_status"] == expected


def test_transport_failure_never_becomes_plaintext_rejected():
    @contextmanager
    def session(*args):
        yield object()
    with patch.object(probe, "cql_session", session), patch.object(probe, "endpoint_info", return_value={}), \
            patch.object(probe.socket, "create_connection", side_effect=TimeoutError):
        with pytest.raises(TimeoutError):
            probe.client_tls({"host": "192.0.2.1"}, {"client_encryption_options": {"enabled": True}}, {})


def test_collector_respects_inventory_without_shell_or_key_discovery():
    inventory = {"all": {"vars": {"ansible_user": "audit", "ansible_port": 2222, "ansible_ssh_private_key_file": "/private/key"},
                         "children": {"cassandra_nodes": {"hosts": {"node": {"ansible_host": "192.0.2.1"}}}}}}
    with patch("checks.access.collector.subprocess.run", return_value=SimpleNamespace(returncode=0, stdout='{"ok":true,"observation":{}}')) as run:
        SSHCollector(inventory, become=True).collect("node", "settings")
    args = run.call_args.args[0]
    assert "-l" in args and "audit" in args and "2222" in args and "/private/key" in args
    assert "StrictHostKeyChecking=yes" in args and not run.call_args.kwargs.get("shell")
    assert args[-2] == "192.0.2.1"


def test_credentials_reject_tls_bypass_options(tmp_path):
    path = tmp_path / "credentials.json"
    path.write_text(json.dumps({"username": "audit", "password": "synthetic", "tls": {"insecure": True}}))
    path.chmod(0o600)
    with pytest.raises(ValueError):
        load_credentials(path)


def test_malformed_node_observation_is_not_accepted():
    inventory = {"all": {"children": {"cassandra_nodes": {"hosts": {"node": {"ansible_host": "192.0.2.1"}}}}}}
    with patch("checks.access.collector.subprocess.run", return_value=SimpleNamespace(returncode=0, stdout='{"ok":true,"observation":[]}')):
        with pytest.raises(CollectionError):
            SSHCollector(inventory).collect("node", "settings")
