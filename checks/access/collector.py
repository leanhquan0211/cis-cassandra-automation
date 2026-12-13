"""SSH transport for TV3; credentials travel only over stdin."""
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
from .common import redact
from .policy import load_yaml

class CollectionError(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

def collector_from_runtime_file(path):
    """Compatibility adapter for TV1's original two-argument checker interface."""
    config=json.loads(Path(path).read_text())
    return SSHCollector(load_yaml(config['inventory']),config['ssh_config'],credentials=load_credentials(config.get('credentials_file')),
                        timeout=config.get('timeout',75))

def load_credentials(path):
    if not path:
        return {}
    with Path(path).open() as source:
        if os.fstat(source.fileno()).st_mode & 0o077:
            raise ValueError("Credentials file must have mode 0600 or stricter")
        value = json.load(source)
    if not isinstance(value, dict) or any(not isinstance(value.get(k), str) or not value[k] for k in ("username", "password")):
        raise ValueError("Credentials require nonempty username/password fields")
    for key in ("tls", "internode_tls"):
        if key in value:
            tls = value[key]
            if (not isinstance(tls, dict) or set(tls) - {"ca_file", "cert_file", "key_file"}
                    or any(not isinstance(path, str) or not path for path in tls.values())
                    or bool(tls.get("cert_file")) != bool(tls.get("key_file"))):
                raise ValueError("Only verified PEM TLS inputs are supported")
    return value

def inventory_nodes(inventory):
    try:
        nodes = inventory["all"]["children"]["cassandra_nodes"]["hosts"]
    except (KeyError, TypeError):
        raise ValueError("Inventory must define cassandra_nodes.hosts") from None
    if not nodes or not isinstance(nodes, dict):
        raise ValueError("Inventory has no Cassandra nodes")
    for name, host in nodes.items():
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", name) or name.startswith("-"):
            raise ValueError("Unsafe inventory alias")
        if not isinstance(host, dict) or not isinstance(host.get("ansible_host"),str):
            raise ValueError("Node address missing from inventory")
    return nodes

class SSHCollector:
    def __init__(self, inventory, ssh_config=None, *, credentials=None, timeout=60, become=True):
        self.nodes = inventory_nodes(inventory)
        self.variables = inventory.get("all", {}).get("vars", {})
        if not isinstance(self.variables, dict) or type(timeout) is not int or timeout <= 0:
            raise ValueError("Invalid inventory variables or timeout")
        self.ssh_config = str(Path(ssh_config).expanduser().resolve()) if ssh_config else None
        self.credentials = credentials or {}
        self.timeout = timeout
        self.become = become
        self.cache = {}

    def collect(self, target, kind):
        key = (target, kind)
        if key not in self.cache:
            self.cache[key] = self._request(target, kind)
        return self.cache[key]

    def revoke(self, target, operation):
        try:
            return self._request(target, "revoke", operation=operation)
        finally:
            self.cache.pop((target, "roles"), None)

    def _request(self, target, kind, **fields):
        node = {**self.variables, **self.nodes[target]}
        request = {"kind":kind,"host":node["ansible_host"],"port":node.get("cql_port",9042),**fields}
        if kind in ("roles", "revoke", "default_password", "client_tls", "audit_event"):
            request.update({k:self.credentials[k] for k in ("username","password")})
        if kind == "datacenter" and "username" in self.credentials:
            request.update({k:self.credentials[k] for k in ("username","password")})
            if "datacenter_probe" in self.credentials:
                request["datacenter_probe"] = self.credentials["datacenter_probe"]
        if kind in ("roles", "datacenter", "revoke", "default_password", "client_tls", "audit_event"):
            if "tls" in self.credentials:
                request["tls"] = self.credentials["tls"]
        if kind == "tls_peers":
            request["internode_tls"] = self.credentials.get("internode_tls")
            request["peers"] = [{"target": name, "host": values["ansible_host"],
                                 "port": values.get("storage_port", 7000),
                                 "server_name": values.get("tls_server_name", values["ansible_host"])}
                                for name, values in self.nodes.items() if name != target]
        source = Path(__file__).with_name("remote_probe.py").read_text()
        python = node.get("audit_python", "/opt/cis-lab/venv/bin/python")
        command = ("sudo -n " if self.become else "") + shlex.quote(python) + " -c " + shlex.quote(source)
        argv = ["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
                "-o", "ConnectTimeout=10", "-T"]
        if self.ssh_config:
            argv += ["-F", self.ssh_config]
        else:
            if node.get("ansible_user"):
                argv += ["-l", node["ansible_user"]]
            argv += ["-p", str(node.get("ansible_port", 22))]
            if node.get("ansible_ssh_private_key_file"):
                argv += ["-i", str(Path(node["ansible_ssh_private_key_file"]).expanduser())]
        destination = target if self.ssh_config else node["ansible_host"]
        argv += ["--", destination, command]
        completed = subprocess.run(argv,
            input=json.dumps(request),text=True,capture_output=True,timeout=self.timeout)
        if completed.returncode:
            try:
                code = json.loads(completed.stdout).get("error_type", "PROBE_FAILED")
                if not isinstance(code,str) or not re.fullmatch(r"[A-Za-z_]+",code):
                    code = "PROBE_FAILED"
            except ValueError:
                code = "SSH_FAILED"
            raise CollectionError(code)
        try:
            payload = json.loads(completed.stdout)
            if payload.get("ok") is not True:
                raise CollectionError("Node reported a collection error")
            observation = redact(payload["observation"])
            if not isinstance(observation, dict):
                raise ValueError("Observation must be a dictionary")
        except (ValueError, KeyError):
            raise CollectionError("Invalid node response") from None
        return observation
