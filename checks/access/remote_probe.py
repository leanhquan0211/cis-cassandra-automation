"""Node operations dispatched explicitly over SSH stdin with Python 3.10."""
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import ssl
import socket
import subprocess
import sys
import tempfile
import time
import uuid
import yaml
import xml.etree.ElementTree as ET

logging.disable(logging.CRITICAL)

def resource_name(value):
    if value == "<all keyspaces>":
        return "data/all"
    if value == "<all roles>":
        return "roles/all"
    for pattern, prefix in [(r"<keyspace ([A-Za-z_][A-Za-z0-9_]*)>", "data/keyspace/"),
                            (r"<role ([^<>]+)>", "roles/")]:
        match = re.fullmatch(pattern, value)
        if match:
            return prefix + match[1]
    match = re.fullmatch(r"<table ([A-Za-z_][A-Za-z0-9_]*)\.([A-Za-z_][A-Za-z0-9_]*)>", value)
    if match:
        return "data/table/" + match[1] + "/" + match[2]
    return "opaque/" + value

def auth_name(config, key, default=None):
    value = config.get(key, default)
    return value.removeprefix("org.apache.cassandra.auth.") if isinstance(value, str) else value

@contextmanager
def cql_session(request, config, login):
    from cassandra.auth import PlainTextAuthProvider
    from cassandra.cluster import Cluster
    from cassandra.policies import WhiteListRoundRobinPolicy
    from cassandra.query import dict_factory
    if auth_name(config, "authenticator") != "PasswordAuthenticator":
        raise RuntimeError("AUTH_PRECONDITION")
    settings = dict(contact_points=[request["host"]], port=request.get("port", 9042),
        protocol_version=4, connect_timeout=8,
        control_connection_timeout=8,
        load_balancing_policy=WhiteListRoundRobinPolicy([request["host"]]),
        schema_metadata_enabled=False, token_metadata_enabled=False,
        auth_provider=PlainTextAuthProvider(username=login["username"], password=login["password"]))
    if config.get("client_encryption_options", {}).get("enabled"):
        tls = request.get("tls", {})
        context = ssl.create_default_context(cafile=tls.get("ca_file"))
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        if tls.get("cert_file"):
            context.load_cert_chain(tls["cert_file"], tls["key_file"])
        settings["ssl_context"] = context
    cluster = Cluster(**settings)
    try:
        session = cluster.connect()
        session.row_factory = dict_factory
        yield session
    finally:
        cluster.shutdown()


def settings(request, config, runtime):
    # Never send the complete YAML: it can contain keystore passwords.
    keys = ("authenticator", "authorizer", "role_manager", "audit_logging_options",
            "server_encryption_options", "client_encryption_options")
    def safe(value):
        if isinstance(value, dict):
            return {str(k): "***" if re.search(r"password|secret|token|key_password", str(k), re.I)
                    else safe(v) for k, v in value.items()}
        if isinstance(value, list):
            return [safe(v) for v in value]
        return value
    return {**runtime, "config": safe({k: config[k] for k in keys if k in config}),
            "evidence": "SSH: parsed Cassandra YAML; systemd process/config identity checked; secrets removed"}


def logging_state(request, config, runtime):
    environment = dict(os.environ, JAVA_HOME="/opt/temurin8", CASSANDRA_CONF="/etc/cassandra")
    output = subprocess.check_output(["/opt/cassandra/bin/nodetool", "getlogginglevels"],
                                     text=True, timeout=20, env=environment)
    levels = {parts[0]: parts[1].upper() for line in output.splitlines()
              if len(parts := line.split()) == 2 and parts[1].upper() in
              {"ALL", "TRACE", "DEBUG", "INFO", "WARN", "ERROR", "OFF"}}
    root = ET.parse("/etc/cassandra/logback.xml").getroot().find("root")
    return {**runtime, "levels": levels, "configured_root": None if root is None else root.get("level"),
            "evidence": "SSH: nodetool getlogginglevels and parsed logback.xml"}


def default_password(request, config, runtime):
    if not runtime["config_loaded"]:
        raise RuntimeError("AUTH_PRECONDITION")
    # An independently successful authenticated connection proves the service is ready.
    with cql_session(request, config, request) as session:
        identity = endpoint_info(session)
    from cassandra import AuthenticationFailed
    from cassandra.cluster import NoHostAvailable
    try:
        with cql_session(request, config, {"username": "cassandra", "password": "cassandra"}) as session:
            if endpoint_info(session)["host_id"] != identity["host_id"]:
                raise RuntimeError("ENDPOINT_IDENTITY_CHANGED")
        outcome = "ACCEPTED"
    except (AuthenticationFailed, NoHostAvailable) as error:
        causes = [error] if isinstance(error, AuthenticationFailed) else list(error.errors.values())
        if not causes or not all(isinstance(cause, AuthenticationFailed) for cause in causes):
            raise
        outcome = "AUTH_FAILED"
    return {**runtime, **identity, "known_login_succeeded": True, "default_login": outcome,
            "evidence": "Pinned CQL: approved audit login succeeded; vendor default login tested with TLS verification when enabled"}


def tls_peers(request, config, runtime):
    peers = request.get("peers", [])
    tls = request.get("internode_tls")
    if not tls or not peers:
        return {**runtime, "complete": False, "checks": [],
                "evidence": "Internode handshake requires PEM trust/client material and another selected endpoint"}
    context = ssl.create_default_context(cafile=tls.get("ca_file"))
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    if tls.get("cert_file"):
        context.load_cert_chain(tls["cert_file"], tls.get("key_file"))
    checks = []
    for peer in peers:
        with socket.create_connection((peer["host"], peer["port"]), timeout=8) as raw:
            with context.wrap_socket(raw, server_hostname=peer.get("server_name", peer["host"])) as secured:
                checks.append({"target": peer["target"], "version": secured.version(), "verified": True})
    return {**runtime, "complete": True, "checks": checks,
            "evidence": "Node-to-node TLS handshakes with required CA and hostname verification; no insecure fallback"}


def client_tls(request, config, runtime):
    if config.get("client_encryption_options", {}).get("enabled") is not True:
        return {**runtime, "tls_login_verified": False, "plaintext_status": "NOT_TESTED",
                "evidence": "Client encryption is disabled in configuration"}
    with cql_session(request, config, request) as session:
        identity = endpoint_info(session)
    # Native protocol OPTIONS is usable before authentication. An ordinary TCP
    # response to it establishes plaintext native transport without altering data.
    with socket.create_connection((request["host"], request.get("port", 9042)), timeout=8) as plain:
        try:
            plain.sendall(bytes.fromhex("040000000500000000"))
            answer = plain.recv(9)
            status = "ACCEPTED" if answer and answer[0] in (0x83, 0x84, 0x85) else "REJECTED"
        except ConnectionResetError:
            status = "REJECTED"
    return {**runtime, **identity, "tls_login_verified": True, "plaintext_status": status,
            "evidence": "Verified TLS CQL login and separate plaintext native OPTIONS rejection test"}


def audit_event(request, config, runtime):
    options = config.get("audit_logging_options", {})
    logger = options.get("logger", {})
    logger = logger.get("class_name") if isinstance(logger, dict) else logger
    observed = {**runtime, "event_verified": False,
                "evidence": "Audit configuration collected; no fresh matching event verified"}
    if options.get("enabled") is not True or str(logger).split(".")[-1] != "BinAuditLogger":
        return observed
    marker = "cis-audit-" + uuid.uuid4().hex
    with cql_session(request, config, request) as session:
        list(session.execute("LIST ROLES /* " + marker + " */", timeout=15))
    environment = dict(os.environ, JAVA_HOME="/opt/temurin8", CASSANDRA_CONF="/etc/cassandra")
    directory = str(options.get("audit_logs_dir", "/var/log/cassandra/audit"))
    # Logs may contain application data: keep viewer output in an anonymous
    # private tempfile, return only whether our unique read-only event exists.
    with tempfile.TemporaryFile(mode="w+t") as output:
        subprocess.run(["/opt/cassandra/tools/bin/auditlogviewer", directory, "--roll_cycle",
                        str(options.get("roll_cycle", "HOURLY"))], stdout=output,
                       stderr=subprocess.DEVNULL, text=True, timeout=25, check=True, env=environment)
        output.seek(0)
        observed["event_verified"] = any(marker in line and "LIST_ROLES" in line for line in output)
    observed["evidence"] = "Read-only uniquely marked LIST ROLES; binary audit viewer matching event=" + str(observed["event_verified"])
    return observed

def endpoint_info(session):
    data = session.execute("SELECT host_id, cluster_name, data_center, release_version FROM system.local", timeout=15).one()
    return {"host_id": str(data["host_id"]), "cluster_name": data["cluster_name"],
            "datacenter": data["data_center"], "cassandra_version": data["release_version"]}

def read_roles(session, request):
    def read_snapshot():
        role_rows = session.execute(
            "SELECT role, is_superuser, can_login, member_of FROM system_auth.roles",
            timeout=15,
        )
        roles = [
            {
                "role": row["role"],
                "is_superuser": row["is_superuser"],
                "can_login": row["can_login"],
                "member_of": sorted(row["member_of"] or []),
            }
            for row in role_rows
        ]
        roles.sort(key=lambda role: role["role"])

        listed_roles = {row["role"] for row in session.execute("LIST ROLES", timeout=15)}
        if listed_roles != {role["role"] for role in roles}:
            raise RuntimeError("INCOMPLETE_ROLE_ENUMERATION")
        if not any(role["role"] == request["username"] and role["is_superuser"] for role in roles):
            raise RuntimeError("AUDIT_SUPERUSER_REQUIRED_FOR_COMPLETENESS")

        permissions = [
            {
                "role": row.get("role", row.get("username")),
                "resource": resource_name(row["resource"]),
                "permission": row["permission"],
            }
            for row in session.execute("LIST ALL PERMISSIONS", timeout=15)
        ]
        permissions.sort(key=lambda grant: (grant["role"], grant["resource"], grant["permission"]))
        return {"roles": roles, "permissions": permissions}

    first = read_snapshot()
    second = read_snapshot()
    if first != second:
        raise RuntimeError("OBSERVATION_CHANGED_DURING_COLLECTION")
    identity = endpoint_info(session)
    peer_ids = {str(row["host_id"]) for row in session.execute("SELECT host_id FROM system.peers_v2", timeout=15)}
    return {
        **first,
        "complete": True,
        "endpoint": request["host"],
        "audit_role": request["username"],
        **identity,
        "cluster_hosts": sorted(peer_ids | {identity["host_id"]}),
        "completeness_basis": "authenticated superuser; full LIST/SELECT enumeration; two equal sequential observations",
        "evidence": "Read-only CQL: system_auth.roles (no hashes), LIST ROLES, LIST ALL PERMISSIONS; endpoint="
        + request["host"],
    }

def roles(request, config):
    if auth_name(config, "authorizer") != "CassandraAuthorizer":
        raise RuntimeError("AUTH_PRECONDITION")
    with cql_session(request, config, request) as session:
        return read_roles(session, request)

def role_state_sha256(observation):
    fields = ("host_id", "cluster_name", "cassandra_version", "roles", "permissions")
    state = {key: observation[key] for key in fields}
    state["roles"] = sorted(state["roles"], key=lambda row: row["role"])
    state["permissions"] = sorted(state["permissions"], key=lambda row: (row["role"], row["resource"], row["permission"]))
    encoded = json.dumps(state, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
    return hashlib.sha256(encoded).hexdigest()

def revoke_statement(grant):
    if set(grant) != {"role", "resource", "permission"} or grant["permission"] not in ("SELECT", "MODIFY"):
        raise ValueError("Only an explicit SELECT or MODIFY grant can be revoked")
    match = re.fullmatch(r"data/table/([A-Za-z_][A-Za-z0-9_]*)/([A-Za-z_][A-Za-z0-9_]*)", grant["resource"])
    if not match or match[1].lower() == "system" or match[1].lower().startswith("system_"):
        raise ValueError("Only a user table can be targeted")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", grant["role"]) or grant["role"] == "cassandra":
        raise ValueError("Only a simple user-defined role can be targeted")
    return f'REVOKE {grant["permission"]} ON TABLE "{match[1]}"."{match[2]}" FROM "{grant["role"]}"'

def revoke(request, config):
    from cassandra.policies import FallthroughRetryPolicy
    from cassandra.query import SimpleStatement

    operation = request["operation"]
    statement = revoke_statement(operation["grant"])
    if auth_name(config, "authorizer") != "CassandraAuthorizer":
        raise RuntimeError("AUTH_PRECONDITION")
    with cql_session(request, config, request) as session:
        observation = read_roles(session, request)
        state = role_state_sha256(observation)
        if state == operation["after_sha256"]:
            return {"changed": False, "state_sha256": state, "host_id": observation["host_id"]}
        if state != operation["before_sha256"] or observation["permissions"].count(operation["grant"]) != 1:
            raise RuntimeError("STALE_ROLE_STATE")
        expiry = datetime.fromisoformat(operation["approval_expires_at_utc"].replace("Z", "+00:00"))
        if datetime.now(timezone.utc) >= expiry:
            raise RuntimeError("APPROVAL_EXPIRED")
        session.execute(SimpleStatement(statement, retry_policy=FallthroughRetryPolicy()), timeout=15)
        updated = read_roles(session, request)
        after = role_state_sha256(updated)
        if after != operation["after_sha256"]:
            raise RuntimeError("REVOKE_POSTCONDITION_UNVERIFIED")
        return {"changed": True, "state_sha256": after, "host_id": updated["host_id"]}

def runtime_config(config_path):
    active = subprocess.check_output(["systemctl","is-active","cassandra"],text=True).strip() == "active"
    pid = int(subprocess.check_output(["systemctl","show","cassandra","--property=MainPID","--value"],text=True))
    environment = dict(part.split("=",1) for part in Path(f"/proc/{pid}/environ").read_bytes().decode().split("\0") if "=" in part)
    args = Path(f"/proc/{pid}/cmdline").read_bytes().decode().split("\0")
    boot = next(int(line.split()[1]) for line in Path("/proc/stat").read_text().splitlines() if line.startswith("btime "))
    # Field 22 after removing parenthesized command name; ticks since boot.
    ticks = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")",1)[1].split()[19])
    start = boot + ticks/os.sysconf("SC_CLK_TCK")
    overrides = [a.split("=",1)[1] for a in args if a.startswith("-Dcassandra.config=")]
    correct_path = environment.get("CASSANDRA_CONF") == str(config_path.parent)
    correct_override = not overrides or overrides == ["file://"+str(config_path)]
    return {"service_active":active, "config_loaded":correct_path and correct_override and config_path.stat().st_mtime <= start+1,
            "config_sha256":hashlib.sha256(config_path.read_bytes()).hexdigest(), "process_start_epoch":start}

def network(request, config, runtime):
    sockets = []
    listeners = subprocess.check_output(["ss", "-H", "-lnt"], text=True)
    for line in listeners.splitlines():
        address, port = line.split()[3].rsplit(":", 1)
        sockets.append({"address": address.strip("[]"), "port": int(port)})

    interfaces = {}
    interface_data = subprocess.check_output(["ip", "-j", "address", "show"], text=True)
    for interface in json.loads(interface_data):
        interfaces[interface["ifname"]] = [address["local"] for address in interface["addr_info"]]

    network_keys = (
        "listen_address", "listen_interface", "rpc_address", "rpc_interface",
        "storage_port", "native_transport_port",
    )
    return {
        "complete": True,
        **runtime,
        "config": {key: config[key] for key in network_keys if key in config},
        "sockets": sockets,
        "interfaces": interfaces,
        "evidence": "SSH: active systemd MainPID, process environment/start time, cassandra.yaml SHA256, ss -lnt and ip -j address",
    }

def datacenter(request, config, runtime):
    observation = dict(runtime, authenticator=auth_name(config, "authenticator", "AllowAllAuthenticator"),
                       network_authorizer=auth_name(config, "network_authorizer", "AllowAllNetworkAuthorizer"),
                       evidence="SSH: running configuration; datacenter checked by pinned CQL endpoint")
    if (not observation["config_loaded"] or observation["authenticator"] != "PasswordAuthenticator"
            or observation["network_authorizer"] != "CassandraNetworkAuthorizer" or "username" not in request):
        return observation
    from cassandra import Unauthorized
    from cassandra.cluster import NoHostAvailable

    with cql_session(request, config, request) as session:
        identity = endpoint_info(session)
        peers = session.execute("SELECT host_id FROM system.peers_v2", timeout=15)
        observation.update(identity, cluster_hosts=sorted({identity["host_id"]} | {str(row["host_id"]) for row in peers}))
    login = request.get("datacenter_probe")
    if not login:
        return observation
    observation["probe_role"] = login["username"]
    try:
        with cql_session(request, config, login) as session:
            if endpoint_info(session)["host_id"] != observation["host_id"]:
                raise RuntimeError("ENDPOINT_IDENTITY_CHANGED")
        observation["probe_status"] = "ALLOWED"
    except (Unauthorized, NoHostAvailable) as error:
        causes = [error] if isinstance(error, Unauthorized) else list(error.errors.values())
        message = "You do not have access to this datacenter (" + observation["datacenter"] + ")"
        if not causes or not all(isinstance(cause, Unauthorized) and message in str(cause) for cause in causes):
            raise
        observation["probe_status"] = "DATACENTER_DENIED"
    return observation

def main():
    request = json.load(sys.stdin)
    config_path = Path(request.get("config_path", "/etc/cassandra/cassandra.yaml"))
    if str(config_path) != "/etc/cassandra/cassandra.yaml":
        raise RuntimeError("UNAPPROVED_CONFIG_PATH")
    raw_config = config_path.read_bytes()
    class UniqueLoader(yaml.SafeLoader):
        pass
    def unique_mapping(loader, node, deep=False):
        result = {}
        for key_node, value_node in node.value:
            key = loader.construct_object(key_node, deep=deep)
            if not isinstance(key, str) or key in result:
                raise ValueError("Duplicate or invalid configuration key")
            result[key] = loader.construct_object(value_node, deep=deep)
        return result
    UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping)
    config = yaml.load(raw_config, Loader=UniqueLoader)
    if not isinstance(config, dict):
        raise ValueError("Cassandra configuration must be a mapping")
    if request["kind"] in ("roles", "network", "datacenter", "revoke", "settings", "logging", "default_password",
                           "tls_peers", "client_tls", "audit_event"):
        runtime = runtime_config(config_path)
        if runtime["config_sha256"] != hashlib.sha256(raw_config).hexdigest():
            raise RuntimeError("CONFIG_CHANGED_DURING_COLLECTION")
        if request["kind"] == "roles":
            if not runtime["config_loaded"]:
                raise RuntimeError("AUTH_PRECONDITION")
            return roles(request, config)
        if request["kind"] == "network":
            return network(request, config, runtime)
        if request["kind"] == "datacenter":
            return datacenter(request, config, runtime)
        if request["kind"] == "settings":
            return settings(request, config, runtime)
        if request["kind"] == "logging":
            return logging_state(request, config, runtime)
        if request["kind"] == "default_password":
            return default_password(request, config, runtime)
        if request["kind"] == "tls_peers":
            return tls_peers(request, config, runtime)
        if request["kind"] == "client_tls":
            return client_tls(request, config, runtime)
        if request["kind"] == "audit_event":
            return audit_event(request, config, runtime)
    if request["kind"] == "revoke":
        with Path("/run/lock/cis-tv3-revoke.lock").open("a") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            if not runtime["config_loaded"]:
                raise RuntimeError("AUTH_PRECONDITION")
            return revoke(request, config)
    raise ValueError("Unknown node operation")

if __name__ == "__main__":
    try:
        print(json.dumps({"ok":True,"observation":main()}))
    except Exception as error:
        # Deliberately omit raw error text; credential values must never reach evidence.
        safe_codes = {"AUTH_PRECONDITION","INCOMPLETE_ROLE_ENUMERATION","AUDIT_SUPERUSER_REQUIRED_FOR_COMPLETENESS",
                      "OBSERVATION_CHANGED_DURING_COLLECTION","UNAPPROVED_CONFIG_PATH","ENDPOINT_IDENTITY_CHANGED",
                      "STALE_ROLE_STATE","REVOKE_POSTCONDITION_UNVERIFIED","APPROVAL_EXPIRED",
                      "CONFIG_CHANGED_DURING_COLLECTION"}
        code = str(error) if isinstance(error,RuntimeError) and str(error) in safe_codes else type(error).__name__
        children = [type(e).__name__ for e in getattr(error,"errors",{}).values()]
        if "AuthenticationFailed" in children or code=="AuthenticationFailed":code="AUTH_FAILED"
        elif code in ("OperationTimedOut","TimeoutError"):code="TIMEOUT"
        elif code=="Unauthorized":code="PERMISSION_DENIED"
        print(json.dumps({"ok":False,"error_type":code}))
        sys.exit(1)
