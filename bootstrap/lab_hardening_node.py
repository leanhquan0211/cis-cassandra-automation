"""Explicit lab operations; invoked over SSH with a private JSON request on stdin.

Not a general cis_lab apply backend. Never prints request/exception text because
both Cassandra configuration and CQL can contain credentials.
"""
import base64
from contextlib import contextmanager
import grp
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import ssl
import subprocess
import sys

logging.disable(logging.CRITICAL)
ENV = dict(os.environ, JAVA_HOME="/opt/temurin8", CASSANDRA_CONF="/etc/cassandra")


def require(condition, message="Lab precondition failed"):
    if not condition:
        raise ValueError(message)


def command(argv, **kwargs):
    return subprocess.run(argv, check=True, capture_output=True, text=True,
                          timeout=180, env=ENV, **kwargs).stdout


def write_private(path, data, *, mode=0o600, cassandra=False):
    path = Path(path)
    temporary = path.with_name(path.name + ".cis-new")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        if cassandra:
            os.chown(temporary, 0, grp.getgrnam("cassandra").gr_gid)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def session(request, *, login=None, encrypted=False):
    from cassandra.auth import PlainTextAuthProvider
    from cassandra.cluster import Cluster
    from cassandra.policies import WhiteListRoundRobinPolicy
    from cassandra.query import dict_factory
    options = dict(contact_points=[request["ip"]], protocol_version=4,
                   load_balancing_policy=WhiteListRoundRobinPolicy([request["ip"]]),
                   connect_timeout=10, control_connection_timeout=10,
                   schema_metadata_enabled=False, token_metadata_enabled=False)
    if login:
        options["auth_provider"] = PlainTextAuthProvider(**login)
    if encrypted:
        context = ssl.create_default_context(cafile="/etc/cassandra/tls/ca.crt")
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain("/etc/cassandra/tls/probe.crt", "/etc/cassandra/tls/probe.key")
        options["ssl_context"] = context
    cluster = Cluster(**options)
    try:
        client = cluster.connect()
        client.row_factory = dict_factory
        if not encrypted:
            # A fresh system_auth uses RF=1 and its only replica may be in the
            # other DC. LOCAL_ONE would incorrectly fail this baseline read.
            from cassandra import ConsistencyLevel
            client.default_consistency_level = ConsistencyLevel.ONE
        yield client
    finally:
        cluster.shutdown()


def identity(client, request):
    row = client.execute("SELECT host_id, cluster_name, release_version, data_center, rack, rpc_address FROM system.local").one()
    require(str(row["host_id"]) == request["host_id"])
    require(row["cluster_name"] == "CISLab" and row["release_version"] == "4.0.19")
    require(row["data_center"] == request["dc"] and row["rack"] == "RACK1")
    require(str(row["rpc_address"]) == request["ip"])
    return {key: str(value) for key, value in row.items()}


def quote_password(value):
    # Generated secrets are deliberately restricted; no arbitrary CQL input.
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", value):
        raise ValueError("Invalid generated secret")
    return "'" + value + "'"


def main(request):
    import yaml
    action = request["action"]
    plan_id = request["plan_id"]
    if not re.fullmatch(r"hardening-[a-f0-9]{32}", plan_id):
        raise ValueError("Invalid plan ID")
    stage = Path("/var/lib/cis-lab-hardening") / plan_id
    config_path = Path("/etc/cassandra/cassandra.yaml")
    config = yaml.safe_load(config_path.read_bytes())
    if action == "baseline":
        require(config["authenticator"].split(".")[-1] == "AllowAllAuthenticator")
        require(config["authorizer"].split(".")[-1] == "AllowAllAuthorizer")
        require(config.get("network_authorizer", "AllowAllNetworkAuthorizer").split(".")[-1] == "AllowAllNetworkAuthorizer")
        require(config.get("client_encryption_options", {}).get("enabled", False) is False)
        require(config.get("server_encryption_options", {}).get("internode_encryption", "none") == "none")
        require(config.get("audit_logging_options", {}).get("enabled", False) is False)
        # java writes its version to stderr; inspect without exposing output.
        version = subprocess.run(["/opt/temurin8/bin/java", "-version"], capture_output=True, text=True, env=ENV, check=True)
        require("1.8.0_472" in version.stderr and "Temurin" in version.stderr)
        with session(request) as client:
            observed = identity(client, request)
            auth_roles = list(client.execute("SELECT role FROM system_auth.roles"))
            require(not auth_roles or {r["role"] for r in auth_roles} <= {"cassandra"})
            keyspaces = list(client.execute("SELECT keyspace_name, replication FROM system_schema.keyspaces"))
            require("cis_demo" not in {r["keyspace_name"] for r in keyspaces})
        return {"identity": observed, "config_sha256": hashlib.sha256(config_path.read_bytes()).hexdigest(),
                "keyspaces": keyspaces, "status": command(["/opt/cassandra/bin/nodetool", "status"])}
    if action == "preseed":
        require(config["authenticator"].split(".")[-1] == "AllowAllAuthenticator")
        with session(request) as client:
            identity(client, request)
            client.execute("ALTER KEYSPACE system_auth WITH replication = {'class':'NetworkTopologyStrategy','DC1':2,'DC2':1}")
        return {"system_auth_replication": {"DC1": 2, "DC2": 1}}
    if action == "repair":
        return {"repair": command(["/opt/cassandra/bin/nodetool", "repair", "--full", "system_auth"])}
    if action == "stage":
        require(hashlib.sha256(config_path.read_bytes()).hexdigest() == request["baseline_sha256"])
        stage.mkdir(parents=True, mode=0o700, exist_ok=False)
        write_private(stage / "baseline.yml", config_path.read_bytes())
        candidate = base64.b64decode(request["candidate"])
        parsed = yaml.safe_load(candidate)
        require(parsed["authenticator"] == "PasswordAuthenticator")
        require(parsed["server_encryption_options"]["internode_encryption"] == "all")
        require(parsed["client_encryption_options"]["enabled"] is True)
        write_private(stage / "candidate.yml", candidate)
        for name, data in request["files"].items():
            require(name in {"ca.crt", "node.crt", "node.key", "node.keystore", "probe.crt", "probe.key"})
            write_private(stage / name, base64.b64decode(data))
        write_private(stage / "store.pass", request["store_password"].encode())
        # Java reads the password from a 0600 file, never from process arguments.
        command(["/opt/temurin8/bin/keytool", "-importcert", "-noprompt", "-alias", "cis-lab-ca",
                 "-file", str(stage / "ca.crt"), "-keystore", str(stage / "node.truststore"),
                 "-storetype", "PKCS12", "-storepass:file", str(stage / "store.pass")])
        for store in ("node.keystore", "node.truststore"):
            command(["/opt/temurin8/bin/keytool", "-list", "-keystore", str(stage / store),
                     "-storetype", "PKCS12", "-storepass:file", str(stage / "store.pass")])
        (stage / "store.pass").unlink()
        return {"candidate_sha256": hashlib.sha256(candidate).hexdigest(), "stores_verified_by_java8": True}
    if action == "drain":
        command(["/opt/cassandra/bin/nodetool", "drain"])
        return {"drained": True}
    if action == "stop":
        result = subprocess.run(["systemctl", "stop", "cassandra"], capture_output=True, text=True, timeout=200)
        require(command(["systemctl", "show", "cassandra", "--property=MainPID", "--value"]).strip() == "0")
        require(subprocess.run(["pgrep", "-f", "[o]rg.apache.cassandra.service.CassandraDaemon"], capture_output=True).returncode == 1)
        command(["systemctl", "reset-failed", "cassandra"])
        return {"stopped": True, "systemctl_stop_exit": result.returncode}
    if action == "install":
        require(command(["systemctl", "show", "cassandra", "--property=MainPID", "--value"]).strip() == "0")
        require(hashlib.sha256(config_path.read_bytes()).hexdigest() == request["baseline_sha256"])
        tls = Path("/etc/cassandra/tls")
        tls.mkdir(mode=0o750, exist_ok=True)
        os.chown(tls, 0, grp.getgrnam("cassandra").gr_gid)
        os.chmod(tls, 0o750)
        for name in ("ca.crt", "node.crt", "node.key", "node.keystore", "node.truststore", "probe.crt", "probe.key"):
            write_private(tls / name, (stage / name).read_bytes(), mode=0o640, cassandra=True)
        audit_dir = Path("/var/log/cassandra/audit")
        audit_dir.mkdir(mode=0o750, exist_ok=True)
        import pwd
        os.chown(audit_dir, pwd.getpwnam("cassandra").pw_uid, grp.getgrnam("cassandra").gr_gid)
        write_private(config_path, (stage / "candidate.yml").read_bytes(), mode=0o640, cassandra=True)
        unit = Path("/etc/systemd/system/cassandra.service")
        old = unit.read_text()
        if "SuccessExitStatus=" not in old:
            write_private(unit, old.replace("Restart=on-failure", "SuccessExitStatus=143\nRestart=on-failure").encode(), mode=0o644)
        command(["systemctl", "daemon-reload"])
        return {"installed": True, "config_sha256": hashlib.sha256(config_path.read_bytes()).hexdigest()}
    if action == "start":
        command(["systemctl", "start", "cassandra"])
        return {"started": True}
    if action in ("admin-create", "admin-verify", "roles-create", "vendor-disable", "verify"):
        login = {"username": "cassandra", "password": "cassandra"} if action == "admin-create" else {
            "username": "lab_dba", "password": request["secrets"]["lab_dba"]}
        with session(request, login=login, encrypted=True) as client:
            observed = identity(client, request)
            if action == "admin-create":
                roles = {r["role"] for r in client.execute("SELECT role FROM system_auth.roles")}
                require(roles == {"cassandra"})
                client.execute("CREATE ROLE lab_dba WITH PASSWORD = " + quote_password(request["secrets"]["lab_dba"]) + " AND LOGIN = true AND SUPERUSER = true")
            elif action == "roles-create":
                client.execute("CREATE KEYSPACE cis_demo WITH replication = {'class':'NetworkTopologyStrategy','DC1':2,'DC2':1}")
                client.execute("CREATE TABLE cis_demo.items (id int PRIMARY KEY, value text)")
                client.execute("CREATE ROLE reader_role WITH LOGIN = false AND SUPERUSER = false")
                client.execute("CREATE ROLE writer_role WITH LOGIN = false AND SUPERUSER = false")
                for role in ("app_reader", "app_writer"):
                    statement = "CREATE ROLE " + role + " WITH PASSWORD = " + quote_password(request["secrets"][role]) + " AND LOGIN = true AND SUPERUSER = false"
                    if role == "app_reader":
                        statement += " AND ACCESS TO DATACENTERS {'DC1'}"
                    client.execute(statement)
                for statement in ("GRANT SELECT ON TABLE cis_demo.items TO reader_role",
                                  "GRANT SELECT ON TABLE cis_demo.items TO writer_role",
                                  "GRANT MODIFY ON TABLE cis_demo.items TO writer_role",
                                  "GRANT reader_role TO app_reader", "GRANT writer_role TO app_writer"):
                    client.execute(statement)
            elif action == "vendor-disable":
                client.execute("REVOKE ALL PERMISSIONS ON ROLE lab_dba FROM cassandra")
                client.execute("ALTER ROLE cassandra WITH PASSWORD = " + quote_password(request["secrets"]["vendor_disabled"]) + " AND LOGIN = false AND SUPERUSER = false")
            elif action == "verify":
                roles = list(client.execute("SELECT role, is_superuser, can_login, member_of FROM system_auth.roles"))
                roles = [{**row, "member_of": sorted(row["member_of"] or [])} for row in roles]
                return {"identity": observed, "roles": roles,
                        "status": command(["/opt/cassandra/bin/nodetool", "status"])}
        return {"identity": observed, "action_completed": action}
    raise ValueError("Unknown explicit lab operation")


if __name__ == "__main__":
    try:
        print(json.dumps({"ok": True, "result": main(json.load(sys.stdin))}, default=str))
    except Exception as error:
        # Include exception class only; raw CQL/config errors may include secrets.
        print(json.dumps({"ok": False, "error_type": type(error).__name__}))
        sys.exit(1)
