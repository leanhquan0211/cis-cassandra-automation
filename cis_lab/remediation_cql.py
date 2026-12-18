"""Pinned verified CQL sessions and reviewed role changes. No raw CQL inputs."""

from contextlib import contextmanager
import ssl
import time
from cis_lab.probes import cassandra as probe
from cis_lab.remediation_support import (
    require,
    identifier,
    resolve_secret,
    protect_role,
    cql_resource,
)


@contextmanager
# Mở CQL session ghim endpoint và giữ xác minh TLS.
def session(ctx, login=None, host=None):
    from cassandra.cluster import Cluster
    from cassandra.auth import PlainTextAuthProvider
    from cassandra.policies import WhiteListRoundRobinPolicy, FallthroughRetryPolicy
    from cassandra.query import dict_factory

    login = login or ctx.request.get("credentials", {})
    host = host or ctx.variables["ansible_host"]
    config = ctx.config()
    enabled = probe.auth_name(config, "authenticator", "AllowAllAuthenticator")
    require(
        enabled in {"AllowAllAuthenticator", "PasswordAuthenticator"},
        "Custom authentication needs a separate reviewed adapter",
    )
    settings = {
        "contact_points": [host],
        "port": ctx.variables.get("cql_port", 9042),
        "protocol_version": 4,
        "load_balancing_policy": WhiteListRoundRobinPolicy([host]),
        "default_retry_policy": FallthroughRetryPolicy(),
        "connect_timeout": 10,
        "control_connection_timeout": 10,
        "schema_metadata_enabled": False,
        "token_metadata_enabled": False,
    }
    if enabled == "PasswordAuthenticator":
        require(
            login.get("username") and login.get("password"),
            "Supply the current CQL administrator credential",
        )
        settings["auth_provider"] = PlainTextAuthProvider(
            username=login["username"], password=login["password"]
        )
    if config.get("client_encryption_options", {}).get("enabled"):
        tls = login.get("tls", {})
        context = ssl.create_default_context(cafile=tls.get("ca_file"))
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        if tls.get("cert_file"):
            context.load_cert_chain(tls["cert_file"], tls["key_file"])
        settings["ssl_context"] = context
    cluster = Cluster(**settings)
    try:
        client = cluster.connect()
        client.row_factory = dict_factory
        yield client
    finally:
        cluster.shutdown()


# Thu role state đầy đủ, xử lý riêng schema auth chưa tồn tại.
def snapshot(ctx):
    login = ctx.request.get("credentials", {})
    config = ctx.config()
    require(
        probe.auth_name(config, "role_manager", "CassandraRoleManager")
        == "CassandraRoleManager",
        "Custom role managers require a reviewed adapter",
    )
    with session(ctx, login) as client:
        if (
            probe.auth_name(config, "authenticator") == "PasswordAuthenticator"
            and probe.auth_name(config, "authorizer") == "CassandraAuthorizer"
        ):
            return probe.read_roles(
                client, {**login, "host": ctx.variables["ansible_host"]}
            )

        tables = {
            r["table_name"]
            for r in client.execute(
                "SELECT table_name FROM system_schema.tables WHERE keyspace_name = 'system_auth'",
                timeout=15,
            )
        }
        if "roles" not in tables:
            require(
                probe.auth_name(config, "authenticator", "AllowAllAuthenticator")
                == "AllowAllAuthenticator"
                and not tables,
                "Cannot establish the existing role state",
            )
            return {
                "complete": True,
                "auth_schema_absent": True,
                "roles": [],
                "permissions": [],
                **probe.endpoint_info(client),
            }

        # Thử lại phép đọc khi endpoint đang hoàn tất khởi động.
        def read():
            role_rows = list(
                client.execute(
                    "SELECT role, is_superuser, can_login, member_of FROM system_auth.roles",
                    timeout=15,
                )
            )
            roles = [
                {**r, "member_of": sorted(r["member_of"] or [])} for r in role_rows
            ]
            perms = []
            if "role_permissions" in tables:
                permission_rows = client.execute(
                    "SELECT role, resource, permissions FROM system_auth.role_permissions",
                    timeout=15,
                )
            else:
                permission_rows = []
            for r in permission_rows:
                resource = r["resource"]
                parts = resource.split("/")
                if resource == "data":
                    resource = "data/all"
                elif len(parts) == 2 and parts[0] == "data":
                    resource = "data/keyspace/" + parts[1]
                elif len(parts) == 3 and parts[0] == "data":
                    resource = "data/table/" + parts[1] + "/" + parts[2]
                elif resource == "roles":
                    resource = "roles/all"
                perms += [
                    {"role": r["role"], "resource": resource, "permission": p}
                    for p in r["permissions"]
                ]
            return sorted(roles, key=lambda r: r["role"]), sorted(
                perms, key=lambda r: (r["role"], r["resource"], r["permission"])
            )

        first = read()
        require(first == read(), "Role data changed during inspection")
        return {
            "roles": first[0],
            "permissions": first[1],
            "complete": True,
            "auth_schema_absent": False,
            **probe.endpoint_info(client),
        }


# Xác minh quản trị đăng nhập được mọi endpoint của đúng cụm.
def verify_login(ctx, login, peers=None):
    hosts = peers or ctx.request.get("peer_ips") or [ctx.variables["ansible_host"]]
    require(len(hosts) == len(set(hosts)), "Duplicate CQL endpoints in the inventory")
    identities = set()
    for host in hosts:
        with session(ctx, login, host) as client:
            identity = probe.endpoint_info(client)
            require(
                identity["host_id"] not in identities,
                "Different endpoint addresses resolve to the same Cassandra node",
            )
            identities.add(identity["host_id"])
            require(
                identity["cluster_name"]
                == ctx.request.get("expected_cluster", identity["cluster_name"]),
                "Administrator endpoint belongs to another cluster",
            )
            values = list(
                client.execute(
                    "SELECT role, is_superuser, can_login FROM system_auth.roles",
                    timeout=15,
                )
            )
            require(
                any(
                    r["role"] == login["username"]
                    and r["is_superuser"]
                    and r["can_login"]
                    for r in values
                ),
                "Replacement login is not a usable administrator",
            )


# Quote định danh CQL đã được kiểm tra.
def quoted(name):
    return '"' + identifier(name) + '"'


# Quote giá trị CQL mà không cho chèn thêm câu lệnh.
def literal(value):
    require(
        isinstance(value, str) and not any(ord(c) < 32 for c in value),
        "Invalid string literal",
    )
    return "'" + value.replace("'", "''") + "'"


# Thực hiện thao tác role được duyệt và kiểm trạng thái trước/sau.
def execute(tx, parameters):
    ctx = tx.ctx
    original = ctx.request.get("credentials", {})
    login = dict(original)
    if parameters.get("administrator"):
        login.update(
            username=identifier(parameters["administrator"]),
            password=resolve_secret(
                tx.inputs, parameters["administrator_password_secret"]
            ),
        )
        verify_login(ctx, login)
        ctx.request["credentials"] = login
        tx.next_credentials = {
            "username": login["username"],
            "password_secret": parameters["administrator_password_secret"],
        }
    require(
        probe.auth_name(ctx.config(), "authorizer") == "CassandraAuthorizer",
        "Apply 2.2 and audit again before CQL remediation",
    )
    before = snapshot(ctx)
    if parameters.get("before_sha256"):
        require(
            probe.role_state_sha256(before) == parameters["before_sha256"],
            "Role state changed before CQL cleanup",
        )
    operations = parameters["operations"]
    existing = {}
    for r in before["roles"]:
        existing[r["role"]] = r
    for operation in operations:
        kind = operation["operation"]
        name = identifier(operation["role"])
        if kind != "ensure_admin" and not (kind == "password" and name == "cassandra"):
            protect_role(name, existing)
        require(
            not (
                name == login.get("username") and kind in {"superuser", "login", "drop"}
            )
            or any(op["operation"] == "ensure_admin" for op in operations),
            "Cannot revoke the executing administrator; supply a verified replacement",
        )
    # A fresh verified replacement is established before any default admin is demoted.
    for index, operation in enumerate(operations):
        kind = operation["operation"]
        name = operation["role"]
        if kind == "ensure_admin":
            proposed = {
                **original,
                "username": name,
                "password": resolve_secret(tx.inputs, operation["password_secret"]),
            }
            if name not in existing:
                tx.record("CQL_ADMIN_CREATE_PENDING", role=name)
                with session(ctx, login) as client:
                    client.execute(
                        "CREATE ROLE "
                        + quoted(name)
                        + " WITH LOGIN = true AND SUPERUSER = true AND PASSWORD = "
                        + literal(proposed["password"]),
                        timeout=20,
                    )
                    client.execute(
                        "GRANT ALL PERMISSIONS ON ALL KEYSPACES TO " + quoted(name),
                        timeout=20,
                    )
                tx.record("CQL_ADMIN_CREATED", role=name)
            else:
                require(
                    existing[name]["is_superuser"] and existing[name]["can_login"],
                    "Existing replacement must already be an approved login superuser; it will not be reset",
                )
            end = time.monotonic() + 45
            while True:
                try:
                    verify_login(ctx, proposed)
                    break
                except Exception:
                    if time.monotonic() >= end:
                        raise RuntimeError(
                            "REPLACEMENT_ADMIN_VERIFICATION_FAILED"
                        ) from None
                    time.sleep(2)
            login = proposed
            ctx.request["credentials"] = login
            tx.next_credentials = {
                "username": name,
                "password_secret": operation["password_secret"],
            }
            tx.record("CQL_ADMIN_VERIFIED_ON_ALL_ENDPOINTS", role=name)
            continue
        if kind == "password":
            value = resolve_secret(tx.inputs, operation["password_secret"])
            require(
                name == "cassandra" and login["username"] != "cassandra",
                "Rotate the vendor password using an alternative administrator",
            )
            query = "ALTER ROLE " + quoted(name) + " WITH PASSWORD = " + literal(value)
        elif kind in {"superuser", "login"}:
            require(
                operation["value"] is False,
                "Only revocation of role privileges is supported",
            )
            query = "ALTER ROLE " + quoted(name) + " WITH " + kind.upper() + " = false"
        elif kind == "membership":
            query = "REVOKE " + quoted(operation["parent"]) + " FROM " + quoted(name)
        elif kind == "permission":
            permission = operation["permission"]
            require(
                permission
                in {
                    "SELECT",
                    "MODIFY",
                    "CREATE",
                    "ALTER",
                    "DROP",
                    "AUTHORIZE",
                    "DESCRIBE",
                    "EXECUTE",
                },
                "Invalid permission",
            )
            query = (
                "REVOKE "
                + permission
                + " ON "
                + cql_resource(operation["resource"])
                + " FROM "
                + quoted(name)
            )
        elif kind == "drop":
            query = "DROP ROLE " + quoted(name)
        else:
            raise ValueError("Unknown reviewed CQL operation")
        tx.record("CQL_OPERATION_PENDING", index=index, operation=kind, role=name)
        with session(ctx, login) as client:
            client.execute(query, timeout=20)
        tx.record("CQL_OPERATION_APPLIED", index=index, operation=kind, role=name)
        if kind == "password":
            # Verify the new credential, not only successful execution of ALTER ROLE.
            end = time.monotonic() + 45
            while True:
                try:
                    for host in ctx.request.get("peer_ips") or [
                        ctx.variables["ansible_host"]
                    ]:
                        with session(
                            ctx, {**original, "username": name, "password": value}, host
                        ) as client:
                            probe.endpoint_info(client)
                    break
                except Exception:
                    if time.monotonic() >= end:
                        raise RuntimeError("NEW_VENDOR_PASSWORD_NOT_VERIFIED") from None
                    time.sleep(2)
    ctx.cache.clear()
    verify_login(ctx, login)
    after = snapshot(ctx)
    if parameters.get("after_sha256"):
        deadline = time.monotonic() + 45
        while (
            probe.role_state_sha256(after) != parameters["after_sha256"]
            and time.monotonic() < deadline
        ):
            time.sleep(2)
            after = snapshot(ctx)
        require(
            probe.role_state_sha256(after) == parameters["after_sha256"],
            "CQL cleanup postcondition hash did not match",
        )
    return after
