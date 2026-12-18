"""Fenced node writes for supported controls, preserving identity and TLS files."""

from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import base64
import fcntl
import hashlib
import importlib
import json
import os
from pathlib import Path
import tempfile
import time
import yaml

BASE = Path("/var/lib/cis-lab/control-transactions")
LOCK = Path("/run/lock/cis-controls.lock")
ALLOWED_FILES = {
    "/etc/cassandra/cassandra.yaml",
    "/etc/cassandra/logback.xml",
    "/etc/cassandra/logback-test.xml",
}


# Băm nội dung để ràng buộc file trước và sau thay đổi.
def sha(data):
    return hashlib.sha256(data).hexdigest()


# Chụp nội dung/metadata cần thiết để phát hiện drift và phục hồi.
def file_state(path, *, content=False):
    path = Path(path)
    info = path.stat()
    attrs = {}
    for name in os.listxattr(path):
        attrs[name] = base64.b64encode(os.getxattr(path, name)).decode()
    result = {
        "uid": info.st_uid,
        "gid": info.st_gid,
        "mode": info.st_mode & 0o777,
        "xattrs": attrs,
        "sha256": sha(path.read_bytes() if path.is_file() else b""),
        "mtime_ns": info.st_mtime_ns,
    }
    if content:
        result["content"] = base64.b64encode(path.read_bytes()).decode()
    return result


# Ghi file thay thế nguyên tử, giữ quyền và extended attributes.
def atomic(path, data, metadata=None):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("Symlink mutation refused")
    fd, name = tempfile.mkstemp(prefix=".cis-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            if metadata:
                os.fchown(stream.fileno(), metadata["uid"], metadata["gid"])
                os.fchmod(stream.fileno(), metadata["mode"])
        if metadata:
            for key in os.listxattr(name):
                if key not in metadata["xattrs"]:
                    os.removexattr(name, key)
            for key, value in metadata["xattrs"].items():
                os.setxattr(name, key, base64.b64decode(value))
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


# Lưu journal fault riêng tư để theo dõi và khôi phục.
def write_state(folder, state):
    atomic(folder / "state.json", json.dumps(state, sort_keys=True).encode())
    os.chmod(folder / "state.json", 0o600)


@contextmanager
# Giữ khóa node để không chạy chồng thao tác thay đổi.
def locked():
    if os.geteuid() != 0:
        raise ValueError("Node mutation requires authorized root execution")
    with LOCK.open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


# Chụp các danh tính và file truy cập phải giữ nguyên.
def protected_state(ctx):
    paths = [
        Path("/etc/passwd"),
        Path("/etc/group"),
        Path("/etc/shadow"),
        Path("/etc/gshadow"),
        Path("/etc/sudoers"),
        Path("/etc/ssh/sshd_config"),
        Path("/etc/cassandra/tls"),
    ]
    paths += list(Path("/etc/sudoers.d").glob("*")) + list(
        Path("/etc/cassandra/tls").glob("*")
    )
    paths += list(Path("/home").glob("*/.ssh/authorized_keys"))
    paths += list(Path("/home").glob("*/.ssh"))
    result = {}
    for p in paths:
        if p.is_file() or p.is_dir():
            result[str(p)] = file_state(p)
    config = deepcopy(ctx.config())
    config.pop("audit_logging_options", None)
    result["cassandra_non_audit_config"] = sha(
        json.dumps(config, sort_keys=True, default=str).encode()
    )
    if ctx.request.get("credentials", {}).get("username"):
        observed = ctx.shared("roles")
        protected = {"lab_dba", "tv1_audit", "tv2_audit", "tv3_audit"}
        identity = {
            "roles": sorted(observed["roles"], key=lambda r: r["role"]),
            "member_permissions": sorted(
                [g for g in observed["permissions"] if g["role"] in protected],
                key=lambda g: (g["role"], g["resource"], g["permission"]),
            ),
        }
        result["cql_identity_state"] = sha(
            json.dumps(identity, sort_keys=True).encode()
        )
    return result


# Đọc mức logging runtime bằng nodetool.
def levels(ctx):
    text = ctx.command(["/opt/cassandra/bin/nodetool", "getlogginglevels"])
    result = {
        p[0]: p[1]
        for line in text.splitlines()
        if len(p := line.split()) == 2
        and p[1] in {"ALL", "TRACE", "DEBUG", "INFO", "WARN", "ERROR", "OFF"}
    }
    if "ROOT" not in result:
        raise ValueError("Missing runtime logging observation")
    return result


# Thu trạng thái logging/audit và quyền được bảo vệ.
def inspect(ctx):
    ctx.cache.clear()
    result = ctx.metadata()
    result["runtime_levels"] = levels(ctx)
    result["protected_state"] = protected_state(ctx)
    result["audit_enabled"] = (
        ctx.config().get("audit_logging_options", {}).get("enabled", False)
    )
    result["service"] = ctx.command(
        [
            "systemctl",
            "show",
            "cassandra",
            "--property=MainPID",
            "--property=ExecMainStartTimestampMonotonic",
        ]
    ).strip()
    active = BASE / "active.json"
    if active.is_file():
        result["active_transaction"] = json.loads(active.read_text()).get("id")
    else:
        result["active_transaction"] = None
    return result


# Chặn thay đổi nếu trạng thái node không còn khớp kế hoạch.
def ensure_same(expected, current):
    if expected != current:
        raise ValueError("Node changed after plan. Collect a fresh audit and plan.")


# Đợi Cassandra hoạt động và các node cần thiết sẵn sàng.
def healthy(ctx):
    end = time.monotonic() + 120
    while time.monotonic() < end:
        try:
            text = ctx.command(["/opt/cassandra/bin/nodetool", "status"])
            ips = ctx.request.get("peer_ips") or [ctx.variables["ansible_host"]]
            lines = text.splitlines()
            if all(
                any(line.startswith("UN ") and ip in line.split() for line in lines)
                for ip in ips
            ):
                return
        except Exception:
            pass
        time.sleep(2)
    raise ValueError("Cluster health was not verified")


# Khôi phục fault đã ghi journal khi file vẫn thuộc trạng thái cho phép.
def restore(folder, state, ctx):
    # Never overwrite concurrent/unrelated changes during recovery.
    current = inspect(ctx)
    if current["protected_state"] != state["protected_state"]:
        raise ValueError("Protected state changed, recovery needs operator")
    for path, record in state["files"].items():
        observed = sha(Path(path).read_bytes())
        if observed not in state["allowed_hashes"][path]:
            raise ValueError("File drift blocks recovery")
    restart = False
    for path, record in state["files"].items():
        raw = base64.b64decode(record["content"])
        if Path(path).read_bytes() != raw:
            atomic(path, raw, record)
            restart = restart or path.endswith("cassandra.yaml")
        os.utime(path, ns=(record["mtime_ns"], record["mtime_ns"]))
    ctx.cache.clear()
    if restart:
        ctx.command(["systemctl", "restart", "cassandra"], timeout=180)
        healthy(ctx)
    for name, level in state["original_levels"].items():
        if restart or name in state["changed_loggers"]:
            ctx.command(["/opt/cassandra/bin/nodetool", "setlogginglevel", name, level])
    state["phase"] = "RECOVERED"
    write_state(folder, state)
    active = BASE / "active.json"
    if active.is_file() and json.loads(active.read_text()).get("id") == state["id"]:
        active.unlink()
    return {
        "recovered": True,
        "method": "private backup recovery, not policy remediation",
    }


# Chờ hết TTL rồi phục hồi khẩn cấp fault còn hiệu lực.
def watchdog(folder, ctx, *, recover_callback=None, active_phases=("FAULTED",)):
    recover_operation = recover_callback or restore
    pid = os.fork()
    if pid:
        os.waitpid(pid, 0)
        return
    try:
        os.setsid()
        if os.fork():
            os._exit(0)
        # Independent process after SSH and its source temporary directory close.
        for fd in (0, 1, 2):
            try:
                os.close(fd)
            except OSError:
                pass
        descriptor = os.open("/dev/null", os.O_RDWR)
        for fd in (0, 1, 2):
            os.dup2(descriptor, fd)
        os.closerange(3, 1024)
        while True:
            state = json.loads((folder / "state.json").read_text())
            if state["phase"] not in active_phases:
                break
            if time.time() >= state["expires_epoch"]:
                try:
                    with locked():
                        state = json.loads((folder / "state.json").read_text())
                        if state["phase"] in active_phases:
                            recover_operation(folder, state, ctx)
                except BlockingIOError:
                    time.sleep(2)
                    continue
                break
            time.sleep(2)
    except BaseException:
        try:
            state = json.loads((folder / "state.json").read_text())
            state["phase"] = "RECOVERY_BLOCKED"
            write_state(folder, state)
        except BaseException:
            pass
    finally:
        os._exit(0)


# Áp dụng fault logging/audit có backup, lock và hậu kiểm.
def perform(request, ctx):
    if ctx.request.get("credentials"):
        from cis_lab.fault_cql import has_fault_roles

        if has_fault_roles(ctx.shared("roles")):
            raise ValueError("Finish the active CQL fault before logging/audit changes")
    if request.get("approval_expires_at_utc") and datetime.now(
        timezone.utc
    ) >= datetime.fromisoformat(
        request["approval_expires_at_utc"].replace("Z", "+00:00")
    ):
        raise ValueError("Change approval expired")
    expected = request["expected"]
    current = inspect(ctx)
    ensure_same(expected, current)
    if current["active_transaction"] and request["kind"] == "fault":
        raise ValueError("A fault transaction is already active")
    healthy(ctx)
    transaction = request["transaction"]
    if len(transaction) != 32 or any(c not in "0123456789abcdef" for c in transaction):
        raise ValueError("Invalid transaction")
    kind = request["kind"]
    if kind not in {"fault", "remediation"}:
        raise ValueError("Unknown mutation kind")
    if not request["actions"]:
        raise ValueError("Empty mutation")
    files = {}
    runtime = {}
    restart = False
    for action in request["actions"]:
        if action["control_id"] not in {"4.1", "4.2"}:
            raise ValueError("Unsupported node mutation")
        module = importlib.import_module(
            "controls.cis_" + action["control_id"].replace(".", "_") + "." + kind
        )
        prepared = module.prepare(ctx, action["parameters"])
        if set(files) & set(prepared["files"]):
            raise ValueError("Overlapping mutation")
        files.update(prepared["files"])
        runtime.update(prepared["runtime_levels"])
        restart = restart or prepared["restart"]
    if set(files) - ALLOWED_FILES:
        raise ValueError("Unapproved configuration path")
    old_config = ctx.config()
    if "/etc/cassandra/cassandra.yaml" in files:
        after = yaml.safe_load(files["/etc/cassandra/cassandra.yaml"])
        before = deepcopy(old_config)
        before.pop("audit_logging_options", None)
        check = deepcopy(after)
        check.pop("audit_logging_options", None)
        if before != check:
            raise ValueError("Non-audit Cassandra keys must not change")
        before_audit = deepcopy(old_config.get("audit_logging_options", {}))
        before_audit.pop("enabled", None)
        after_audit = deepcopy(after.get("audit_logging_options", {}))
        after_audit.pop("enabled", None)
        if before_audit != after_audit:
            raise ValueError("Only audit enabled can change")
    BASE.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(BASE, 0o700)
    folder = BASE / transaction
    folder.mkdir(mode=0o700)
    state = {
        "schema_version": "2.0",
        "id": transaction,
        "phase": "PREPARED",
        "kind": kind,
        "original_levels": current["runtime_levels"],
        "changed_loggers": list(runtime),
        "protected_state": current["protected_state"],
        "files": {p: file_state(p, content=True) for p in files},
        "allowed_hashes": {
            p: [sha(Path(p).read_bytes()), sha(data)] for p, data in files.items()
        },
        "expires_epoch": time.time() + request.get("ttl", 300),
    }
    if not 180 <= request.get("ttl", 300) <= 900:
        raise ValueError("Fault TTL outside supported range")
    write_state(folder, state)
    try:
        for path, data in files.items():
            atomic(path, data, state["files"][path])
        ctx.cache.clear()
        if restart:
            ctx.command(["systemctl", "restart", "cassandra"], timeout=180)
            healthy(ctx)
            # A restart must not discard unrelated runtime logging overrides.
            for name, level in current["runtime_levels"].items():
                if name not in runtime:
                    ctx.command(
                        ["/opt/cassandra/bin/nodetool", "setlogginglevel", name, level]
                    )
        for name, level in runtime.items():
            ctx.command(["/opt/cassandra/bin/nodetool", "setlogginglevel", name, level])
        ctx.cache.clear()
        after = inspect(ctx)
        for path, record in state["files"].items():
            actual = file_state(path)
            if any(actual[k] != record[k] for k in ("uid", "gid", "mode", "xattrs")):
                raise ValueError("File permissions were not preserved")
        if after["protected_state"] != current["protected_state"]:
            raise ValueError("Identity or TLS state changed")
        if any(
            after["runtime_levels"].get(name) != level
            for name, level in runtime.items()
        ):
            raise ValueError("Runtime logging postcondition failed")
        if any(
            after["runtime_levels"].get(name) != level
            for name, level in current["runtime_levels"].items()
            if name not in runtime
        ):
            raise ValueError("Unrelated runtime logger changed")
        audit_action = next(
            (a for a in request["actions"] if a["control_id"] == "4.2"), None
        )
        if (
            audit_action
            and after["audit_enabled"] != audit_action["parameters"]["enabled"]
        ):
            raise ValueError("Audit postcondition failed")
        if kind == "fault":
            state["phase"] = "FAULTED"
        else:
            state["phase"] = "APPLIED"
        write_state(folder, state)
        if kind == "fault":
            atomic(BASE / "active.json", json.dumps({"id": transaction}).encode())
            os.chmod(BASE / "active.json", 0o600)
            watchdog(folder, ctx)
        elif current["active_transaction"]:
            active_folder = BASE / current["active_transaction"]
            previous = json.loads((active_folder / "state.json").read_text())
            for path in previous["allowed_hashes"]:
                previous["allowed_hashes"][path].append(sha(Path(path).read_bytes()))
            # A partial repair leaves the watchdog protecting the remaining fault.
            if (
                after["runtime_levels"].get("ROOT") != "OFF"
                and after["audit_enabled"] is True
            ):
                previous["phase"] = "REMEDIATED"
                (BASE / "active.json").unlink(missing_ok=True)
            write_state(active_folder, previous)
        return {
            "changed": True,
            "transaction": transaction,
            "restart": restart,
            "protected_state_unchanged": True,
            "recovery_used": False,
            "fault": kind == "fault",
            "after": inspect(ctx),
        }
    except BaseException:
        try:
            restore(folder, state, ctx)
        except BaseException:
            state["phase"] = "RECOVERY_BLOCKED"
            write_state(folder, state)
        raise


# Chọn thao tác inspect, fault, recover hoặc watchdog đã hỗ trợ.
def dispatch(request, ctx):
    with locked():
        if request["operation"] == "inspect":
            return inspect(ctx)
        if request["operation"] == "execute":
            return perform(request, ctx)
        if request["operation"] == "recover":
            identifier = request["transaction"]
            if len(identifier) != 32 or any(
                c not in "0123456789abcdef" for c in identifier
            ):
                raise ValueError("Invalid recovery transaction")
            folder = BASE / identifier
            state = json.loads((folder / "state.json").read_text())
            if state.get("schema_version") != "2.0":
                raise ValueError("Unsupported recovery journal")
            return restore(folder, state, ctx)
        raise ValueError("Unknown explicit operation")
