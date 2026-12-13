"""Operator-invoked recipe for the reviewed three-node lab hardening plan.

Run on controller Linux from repository root. Each mutation needs --execute.
This does not enable the generic cis_lab apply command or approve any policy.
"""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import shlex
import subprocess
import sys
import time

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from config.render import load_mapping, merge_cassandra_yaml


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition, message="Lab precondition failed"):
    if not condition:
        raise ValueError(message)


def private_write(path, value):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        stream.write(value)


def validate_inputs(plan_path, inventory_path):
    plan = json.loads(plan_path.read_text())
    require(digest(plan_path) == plan_path.with_name("plan.sha256").read_text().split()[0], "Plan changed")
    require(digest(inventory_path) == plan["inventory_sha256"], "Inventory changed")
    require(digest(ROOT / plan["policy_candidate"]) == plan["policy_sha256"], "Policy candidate changed")
    for name, expected in plan["desired_files_sha256"].items():
        require(digest(ROOT / name) == expected, "Desired dictionary changed")
    inventory = load_mapping(inventory_path)
    nodes = inventory["all"]["children"]["cassandra_nodes"]["hosts"]
    require(set(nodes) == set(plan["targets"]) and len(nodes) == 3)
    for name, node in nodes.items():
        require(node["ansible_host"] == plan["targets"][name]["ip"])
        require(node["datacenter"] == plan["targets"][name]["dc"])
    proof = json.loads((Path.home() / ".config/cis-lab/checkpoint-restore-verification.json").read_text())
    require(plan["checkpoint_restore_evidence"]["matching_control_target_status_pairs"] == 50)
    require(proof["checkpoint"] == plan["checkpoint"] and proof["node_count"] == 3)
    require(proof["state"] == "RESTORED_BASELINE")
    require(proof["host_ids_before"] == proof["host_ids_after"] == plan["checkpoint_restore_evidence"]["persistent_host_ids"])
    return plan, inventory


class Recipe:
    def __init__(self, plan, inventory, private, authorization_reference=None):
        self.plan, self.inventory, self.private = plan, inventory, private
        self.authorization_reference = authorization_reference
        self.nodes = inventory["all"]["children"]["cassandra_nodes"]["hosts"]
        self.variables = inventory["all"]["vars"]
        self.node_source = (ROOT / "bootstrap/lab_hardening_node.py").read_text()

    def record(self, event, **data):
        record = {"time": datetime.now(timezone.utc).isoformat(), "event": event, **data}
        with (self.private / "operations.jsonl").open("a") as stream:
            stream.write(json.dumps(record) + "\n")
        print(json.dumps(record), flush=True)

    def request(self, name, action, *, timeout=220, **fields):
        node = {**self.variables, **self.nodes[name]}
        ip = node["ansible_host"]
        request = {"action": action, "plan_id": self.plan["plan_id"], "ip": ip,
                   "host_id": self.plan["checkpoint_restore_evidence"]["persistent_host_ids"][ip],
                   "dc": node["datacenter"], **fields}
        argv = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=10",
                "-i", str(Path(node["ansible_ssh_private_key_file"]).expanduser()),
                node["ansible_user"] + "@" + ip,
                "sudo -n /opt/cis-lab/venv/bin/python -c " + shlex.quote(self.node_source)]
        completed = subprocess.run(argv, input=json.dumps(request), capture_output=True, text=True, timeout=timeout)
        try:
            answer = json.loads(completed.stdout)
        except ValueError:
            raise RuntimeError(name + ": SSH/operation failed; output suppressed") from None
        if completed.returncode or answer.get("ok") is not True:
            self.record("operation_failed", target=name, action=action, error_type=answer.get("error_type", "OPERATION_FAILED"))
            raise RuntimeError(name + ": " + action + ": " + answer.get("error_type", "OPERATION_FAILED"))
        self.record(action, target=name, result=answer["result"])
        return answer["result"]

    def openssl(self, *args):
        completed = subprocess.run(["openssl", *map(str, args)], capture_output=True, text=True, timeout=45)
        if completed.returncode:
            raise RuntimeError("OpenSSL preparation failed; private output suppressed")

    def certificate(self, ca, folder, common_name, san):
        folder.mkdir(mode=0o700)
        self.openssl("genrsa", "-out", folder / "node.key", "2048")
        self.openssl("req", "-new", "-key", folder / "node.key", "-out", folder / "node.csr", "-subj", "/CN=" + common_name)
        (folder / "extensions.cnf").write_text("[node]\nsubjectAltName=" + san + "\nbasicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth,clientAuth\n")
        self.openssl("x509", "-req", "-in", folder / "node.csr", "-CA", ca / "ca.crt", "-CAkey", ca / "ca.key",
                     "-set_serial", "0x" + secrets.token_hex(16), "-out", folder / "node.crt", "-days", "365", "-sha256",
                     "-extfile", folder / "extensions.cnf", "-extensions", "node")
        self.openssl("verify", "-CAfile", ca / "ca.crt", "-verify_hostname", common_name, folder / "node.crt")

    def prepare(self):
        require(bool(self.authorization_reference), "An actual authorization reference is required")
        self.private.mkdir(mode=0o700, parents=True, exist_ok=False)
        self.record("operator_authorization_reference", basis=self.authorization_reference,
                    plan_sha256=digest(ROOT / "plans/hardening-20261213/plan.json"), policy_approved=False)
        baseline = {name: self.request(name, "baseline") for name in self.nodes}
        private_write(self.private / "baseline.json", json.dumps(baseline, indent=2))
        values = {key: secrets.token_urlsafe(36) for key in ("lab_dba", "app_reader", "app_writer", "vendor_disabled")}
        values["stores"] = {name: secrets.token_urlsafe(36) for name in self.nodes}
        private_write(self.private / "secrets.json", json.dumps(values))
        ca = self.private / "ca"
        ca.mkdir(mode=0o700)
        self.openssl("genrsa", "-out", ca / "ca.key", "3072")
        self.openssl("req", "-x509", "-new", "-sha256", "-key", ca / "ca.key", "-out", ca / "ca.crt", "-days", "365",
                     "-subj", "/CN=CISLab private audit CA", "-addext", "basicConstraints=critical,CA:TRUE",
                     "-addext", "keyUsage=critical,keyCertSign,cRLSign")
        # Per-node probe identities; never distribute the CA signing key.
        for name, node in self.nodes.items():
            folder = self.private / name
            folder.mkdir(mode=0o700)
            leaf = folder / "leaf"
            # Export happens after creating the certificate, with the private password file.
            self.certificate(ca, leaf, name, "DNS:" + name + ",IP:" + node["ansible_host"])
            private_write(leaf / "store.pass", values["stores"][name])
            self.openssl("pkcs12", "-export", "-in", leaf / "node.crt", "-inkey", leaf / "node.key", "-certfile", ca / "ca.crt",
                         "-name", name, "-out", leaf / "node.keystore", "-passout", "file:" + str(leaf / "store.pass"),
                         "-keypbe", "PBE-SHA1-3DES", "-certpbe", "PBE-SHA1-3DES", "-macalg", "sha256")
            self.openssl("verify", "-CAfile", ca / "ca.crt", "-verify_ip", node["ansible_host"], leaf / "node.crt")
            self.certificate(ca, folder / "probe", "audit-" + name, "DNS:audit-" + name)
        private_write(self.private / "policy.yml", (ROOT / self.plan["policy_candidate"]).read_text())
        tls = {"ca_file": "/etc/cassandra/tls/ca.crt", "cert_file": "/etc/cassandra/tls/probe.crt", "key_file": "/etc/cassandra/tls/probe.key"}
        credentials = {"username": "lab_dba", "password": values["lab_dba"],
                       "datacenter_probe": {"username": "app_reader", "password": values["app_reader"]},
                       "tls": tls, "internode_tls": {**tls, "cert_file": "/etc/cassandra/tls/node.crt", "key_file": "/etc/cassandra/tls/node.key"}}
        private_write(self.private / "credentials.json", json.dumps(credentials))
        self.record("prepared", secrets_location="outside Git; mode 0600; private directories 0700")

    def activate(self):
        require(not (self.private / "activated.json").exists(), "Activation is not replayable; restore B0 first")
        baseline = json.loads((self.private / "baseline.json").read_text())
        values = json.loads((self.private / "secrets.json").read_text())
        # Precondition all nodes before changing the first one.
        for name in self.nodes:
            current = self.request(name, "baseline")
            require(current["config_sha256"] == baseline[name]["config_sha256"])
        self.request(next(iter(self.nodes)), "preseed")
        for name in self.nodes:
            self.request(name, "repair")
        for name in self.nodes:
            # Base is read privately; never write its keystore passwords into artifacts.
            ip = self.nodes[name]["ansible_host"]
            read = subprocess.run(["ssh", "-i", str(Path(self.variables["ansible_ssh_private_key_file"]).expanduser()),
                                   "-o", "StrictHostKeyChecking=yes", "-o", "BatchMode=yes",
                                   self.variables["ansible_user"] + "@" + ip, "sudo -n cat /etc/cassandra/cassandra.yaml"],
                                  capture_output=True, text=True, check=True)
            candidate = yaml.safe_load(read.stdout)
            require(hashlib.sha256(read.stdout.encode()).hexdigest() == baseline[name]["config_sha256"])
            dictionaries = load_mapping(ROOT / "plans/hardening-20261213/desired" / (name + ".yml"))
            for owner, updates in dictionaries.items():
                def resolve(value):
                    if isinstance(value, dict):
                        return {key: resolve(item) for key, item in value.items()}
                    if isinstance(value, list):
                        return [resolve(item) for item in value]
                    if isinstance(value, str) and value.startswith("$SECRET:"):
                        require(value == "$SECRET:" + name + ".store_password")
                        return values["stores"][name]
                    return value
                candidate = merge_cassandra_yaml(candidate, resolve(updates), owner)
            folder = self.private / name
            files = {"ca.crt": self.private / "ca/ca.crt", "node.crt": folder / "leaf/node.crt",
                     "node.key": folder / "leaf/node.key", "node.keystore": folder / "leaf/node.keystore",
                     "probe.crt": folder / "probe/node.crt", "probe.key": folder / "probe/node.key"}
            self.request(name, "stage", baseline_sha256=baseline[name]["config_sha256"],
                         candidate=base64.b64encode(yaml.safe_dump(candidate, sort_keys=False).encode()).decode(),
                         store_password=values["stores"][name],
                         files={key: base64.b64encode(path.read_bytes()).decode() for key, path in files.items()})
        for name in self.nodes:
            self.request(name, "drain")
        for name in self.nodes:
            self.request(name, "stop")
        for name in self.nodes:
            self.request(name, "install", baseline_sha256=baseline[name]["config_sha256"])
        for name in self.nodes:
            self.request(name, "start")
        private_write(self.private / "activated.json", json.dumps({"at": datetime.now(timezone.utc).isoformat()}))
        self.record("activated", note="All three configurations installed before any node restart; admin bootstrap still required")

    def roles(self):
        require((self.private / "activated.json").exists())
        require(not (self.private / "roles-complete.json").exists(), "Roles already provisioned")
        values = json.loads((self.private / "secrets.json").read_text())
        first = next(iter(self.nodes))
        # Default role creation and full cluster convergence may take a minute.
        for attempt in range(24):
            try:
                self.request(first, "admin-create", secrets=values)
                break
            except RuntimeError:
                if attempt == 23:
                    raise
                time.sleep(5)
        for name in self.nodes:
            for attempt in range(18):
                try:
                    self.request(name, "admin-verify", secrets=values)
                    break
                except RuntimeError:
                    if attempt == 17:
                        raise
                    time.sleep(5)
        # No vendor demotion until replacement admin authenticated on ALL nodes.
        self.request(first, "roles-create", secrets=values)
        self.request(first, "vendor-disable", secrets=values)
        for name in self.nodes:
            self.request(name, "repair")
        private_write(self.private / "roles-complete.json", json.dumps({"at": datetime.now(timezone.utc).isoformat()}))
        self.verify()

    def verify(self):
        values = json.loads((self.private / "secrets.json").read_text())
        for name in self.nodes:
            self.request(name, "verify", secrets=values)


def main(argv=None):
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("prepare", "activate", "roles", "verify"))
    parser.add_argument("--plan", type=Path, default=ROOT / "plans/hardening-20261213/plan.json")
    parser.add_argument("--inventory", type=Path, default=ROOT / "inventories/azure.yml")
    parser.add_argument("--private-dir", type=Path, required=True)
    parser.add_argument("--execute", action="store_true", help="Explicitly invoke mutations after owner authorization")
    parser.add_argument("--authorization-reference", help="Reference to the actual owner approval/change window; does not itself grant permission")
    args = parser.parse_args(argv)
    if args.phase != "verify" and not args.execute:
        parser.error("Mutation requires --execute and an authorized lab change window")
    if args.phase != "verify" and not args.authorization_reference:
        parser.error("Record the actual authorization reference; the recipe cannot invent approval")
    private = args.private_dir.expanduser().resolve()
    if private.is_relative_to(ROOT) or private == Path.home() or private == Path("/"):
        parser.error("Use a dedicated private directory outside the repository")
    plan, inventory = validate_inputs(args.plan, args.inventory)
    getattr(Recipe(plan, inventory, private, args.authorization_reference), args.phase)()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        # Operational errors name only known phases/targets, never raw exceptions.
        print("Lab recipe stopped: " + type(error).__name__ + "; inspect safe operations journal; no automatic auth bypass", file=sys.stderr)
        sys.exit(1)
