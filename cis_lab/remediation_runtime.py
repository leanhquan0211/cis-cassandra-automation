"""Node executor for the twenty control backends, with private change journals.

Filesystem rollback is bounded to owned writes. CQL/package/data side effects
are explicitly recorded as requiring review when they cannot be safely undone.
"""

from copy import deepcopy
from datetime import datetime, timezone
import base64
import hashlib
import importlib
import json
import os
import pwd
import re
import subprocess
from pathlib import Path
import yaml
from config.render import merge_cassandra_yaml, NAMESPACE_OWNERSHIP
from cis_lab.node_mutations import locked, file_state, atomic, healthy, levels
from cis_lab.remediation_support import (
    require,
    PROTECTED_LINUX,
    PROTECTED_ROLES,
    options,
    sha_object,
)
from cis_lab import remediation_cql as cql

BASE = Path("/var/lib/cis-lab/remediation-transactions")
YAML = Path("/etc/cassandra/cassandra.yaml")


# Tạo dấu vết nội dung/metadata file cần theo dõi.
def fingerprint(path):
    state = file_state(path)
    return {k: state[k] for k in ("uid", "gid", "mode", "xattrs", "sha256")}


# Thu user, sudo, SSH, CQL và TLS cần giữ nguyên.
def protected(ctx, roles):
    identities = {}
    for name in PROTECTED_LINUX:
        try:
            account = pwd.getpwnam(name)
        except KeyError:
            continue
        record = {
            "uid": account.pw_uid,
            "gid": account.pw_gid,
            "home": account.pw_dir,
            "shell": account.pw_shell,
            "groups": sorted(os.getgrouplist(name, account.pw_gid)),
        }
        result = subprocess.run(
            ["sudo", "-n", "-l", "-U", name],
            text=True,
            capture_output=True,
            timeout=15,
            env={**os.environ, "LC_ALL": "C"},
        )
        record["sudo"] = hashlib.sha256(
            (str(result.returncode) + result.stdout + result.stderr).encode()
        ).hexdigest()
        identities[name] = record
    paths = [Path("/etc/ssh/sshd_config"), Path("/etc/cassandra/tls")]
    paths += list(Path("/etc/ssh/sshd_config.d").glob("*")) + list(
        Path("/etc/cassandra/tls").rglob("*")
    )
    paths += list(Path("/home").glob("*/.ssh")) + list(Path("/home").glob("*/.ssh/*"))
    fs = {}
    for p in paths:
        if (p.is_file() or p.is_dir()) and (not p.is_symlink()):
            fs[str(p)] = fingerprint(p)
    from cis_lab.control_utils import closures

    by_name = {}
    for r in roles["roles"]:
        by_name[r["role"]] = r
    if by_name:
        ancestry = closures(by_name)
    else:
        ancestry = {}
    guarded = {}
    for name in PROTECTED_ROLES:
        if name in by_name:
            effective = sorted(
                (g for g in roles["permissions"] if g["role"] in ancestry[name]),
                key=lambda g: (g["role"], g["resource"], g["permission"]),
            )
            guarded[name] = {"role": by_name[name], "effective_permissions": effective}
    return {"linux": identities, "files": fs, "roles": guarded}


# Đọc trạng thái hiện tại để ràng buộc thao tác với plan.
def inspect(ctx):
    ctx.cache.clear()
    role_data = cql.snapshot(ctx)
    return {
        **ctx.metadata(),
        "roles_sha256": sha_object(role_data),
        "role_state": role_data,
        "runtime_levels": levels(ctx),
        "protected": protected(ctx, role_data),
        "server_mode": ctx.config()
        .get("server_encryption_options", {})
        .get("internode_encryption", "none"),
        "service": ctx.command(
            [
                "systemctl",
                "show",
                "cassandra",
                "--property=MainPID",
                "--property=ExecMainStartTimestampMonotonic",
            ]
        ),
    }


# Từ chối kết quả làm đổi quyền hoặc vật liệu truy cập được bảo vệ.
def assert_preserved(before, after):
    require(
        before["linux"] == after["linux"],
        "Protected Linux identity or sudo permissions changed",
    )
    for path, value in before["files"].items():
        require(
            after["files"].get(path) == value, "Existing SSH/TLS file or ACL changed"
        )
    for role, value in before["roles"].items():
        require(
            after["roles"].get(role) == value,
            "Existing owner/member CQL privileges changed",
        )


class Transaction:
    # Tạo giao dịch riêng, nạp đầu vào và ghi journal ban đầu.
    def __init__(self, ctx, request):
        self.ctx = ctx
        self.request = request
        self.inputs = request.get("remediation_inputs", {})
        self.identifier = request["transaction"]
        require(
            re.fullmatch(r"[0-9a-f]{32}", self.identifier),
            "Invalid transaction identifier",
        )
        BASE.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(BASE, 0o700)
        self.folder = BASE / self.identifier
        self.folder.mkdir(mode=0o700)
        self.state = {
            "schema_version": "2.0",
            "phase": "PREPARED",
            "id": self.identifier,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "files": {},
            "links": {},
            "directories": [],
            "events": [],
            "irreversible_effects": False,
        }
        self.next_credentials = None
        self.stopped = False
        self.runtime_updates = {}
        self.original_levels = levels(ctx)
        self.persist()

    # Lưu trạng thái giao dịch trong thư mục chỉ root truy cập.
    def persist(self):
        atomic(
            self.folder / "state.json", json.dumps(self.state, sort_keys=True).encode()
        )
        os.chmod(self.folder / "state.json", 0o600)

    # Ghi sự kiện đã lọc bí mật trước/sau thao tác có tác động.
    def record(self, event, **values):
        self.state["events"].append({"event": event, **values})
        self.state["irreversible_effects"] = True
        self.persist()

    # Chạy argv có kiểm soát và ghi dấu vết thao tác.
    def run(self, argv, *, timeout=180, env=None, cwd=None):
        program = Path(argv[0]).name
        self.state["last_command"] = program + (" " + argv[1] if len(argv) > 1 else "")
        if program in {"useradd", "groupadd", "usermod", "gpasswd"} or (
            program == "apt-get" and "install" in argv and "--simulate" not in argv
        ):
            self.state["irreversible_effects"] = True
        self.persist()
        result = subprocess.run(
            argv,
            text=True,
            capture_output=True,
            timeout=timeout,
            cwd=cwd,
            env={
                **os.environ,
                "LC_ALL": "C",
                "JAVA_HOME": "/opt/temurin8",
                "CASSANDRA_CONF": "/etc/cassandra",
                **(env or {}),
            },
        )
        if result.returncode:
            raise RuntimeError("REMEDIATION_COMMAND_FAILED")
        return result.stdout + result.stderr

    # Tạo thư mục được phép và ghi lại metadata cần thiết.
    def mkdir(self, path, mode=0o700, gid=0):
        path = Path(path)
        require(
            path.is_absolute() and ".." not in path.parts, "Invalid managed directory"
        )
        missing = []
        parent = path
        while not parent.exists():
            missing.append(parent)
            parent = parent.parent
        require(not parent.is_symlink(), "Managed parent must not be a symlink")
        for item in reversed(missing):
            item.mkdir(mode=mode)
            os.chown(item, 0, gid)
            self.state["directories"].append(str(item))
            self.persist()

    # Sao lưu rồi ghi file được phép, giữ owner/mode/xattr.
    def write(self, path, content, mode=None, gid=None):
        path = Path(path)
        approved = (
            path == YAML
            or str(path)
            in {
                "/etc/cassandra/logback.xml",
                "/etc/cassandra/logback-test.xml",
                "/etc/systemd/system/cassandra.service.d/90-cis-service.conf",
                "/etc/sudoers",
                "/etc/chrony/chrony.conf",
                "/etc/systemd/timesyncd.conf.d/90-cis-time.conf",
            }
            or (
                path.parent == Path("/etc/sudoers.d")
                and re.fullmatch(r"[A-Za-z0-9_.-]+", path.name)
            )
            or str(path).startswith(
                "/etc/cassandra/tls/cis-remediation/"
                + self.request.get("plan_id", self.identifier)
                + "/"
            )
        )
        require(approved, "Unapproved write path")
        require(not path.is_symlink(), "Symlink mutation refused")
        key = str(path)
        if key not in self.state["files"]:
            self.state["files"][key] = {
                "exists": path.exists(),
                **(file_state(path, content=True) if path.exists() else {}),
            }
            self.persist()
        metadata = self.state["files"][key]
        if not metadata["exists"]:
            metadata = {
                **metadata,
                "uid": 0,
                "gid": gid if gid is not None else 0,
                "mode": mode or 0o600,
                "xattrs": {},
            }
        require(
            path.parent.is_dir() and not path.parent.is_symlink(),
            "Missing or symlink write parent",
        )
        atomic(path, content, metadata)
        self.state["files"][key]["owned_sha256"] = hashlib.sha256(content).hexdigest()
        self.persist()

    # Ghép cấu hình đúng namespace và từ chối sửa khóa của owner khác.
    def yaml(self, owner, values, remove=()):
        require(
            all(NAMESPACE_OWNERSHIP.get(k) == owner for k in remove),
            "Cross-namespace removal",
        )
        config = deepcopy(self.ctx.config())
        for key in remove:
            config.pop(key, None)
        candidate = merge_cassandra_yaml(config, values, owner)
        self.write(YAML, yaml.safe_dump(candidate, sort_keys=False).encode())
        self.ctx.cache.clear()

    # Dừng Cassandra, tùy chọn drain trước khi thay phiên bản.
    def stop(self, drain=False):
        if self.stopped:
            return
        if drain:
            self.ctx.command(["/opt/cassandra/bin/nodetool", "drain"], timeout=300)
        self.run(["systemctl", "stop", "cassandra"], timeout=180)
        self.stopped = True

    # Khởi động Cassandra và áp dụng lại mức logging cần giữ.
    def start(self):
        if not self.stopped:
            return
        self.run(["systemctl", "daemon-reload"])
        self.run(["systemctl", "start", "cassandra"], timeout=180)
        self.stopped = False
        self.ctx.cache.clear()
        healthy(self.ctx)
        for name, value in {**self.original_levels, **self.runtime_updates}.items():
            self.ctx.command(
                ["/opt/cassandra/bin/nodetool", "setlogginglevel", name, value]
            )

    # Đổi symlink bản phát hành sau khi kiểm đường dẫn được phép.
    def switch_link(self, path, target):
        path = Path(path)
        target = Path(target).resolve()
        require(
            str(path) in {"/opt/cassandra", "/opt/temurin8"}
            and target.is_relative_to(Path("/opt/cis-lab/releases")),
            "Unapproved release link",
        )
        if path.is_symlink():
            previous = {"target": os.readlink(path)}
        else:
            previous = {
                "directory": str(
                    path.parent / (".cis-previous-" + path.name + "-" + self.identifier)
                )
            }
        require(path.exists(), "Existing runtime must be present for rollback")
        self.state["links"][str(path)] = {"before": previous, "after": str(target)}
        self.persist()
        if not path.is_symlink():
            require(
                not Path(previous["directory"]).exists(),
                "Retained runtime path already exists",
            )
            os.replace(path, previous["directory"])
        staged = path.parent / (".cis-link-" + self.identifier)
        require(
            not staged.exists() and not staged.is_symlink(),
            "Temporary runtime link already exists",
        )
        staged.symlink_to(target, target_is_directory=True)
        os.replace(staged, path)

    # Phục hồi file thuộc giao dịch, không giả hoàn tác side effect CQL/gói.
    def rollback_files(self):
        require(
            not self.state.get("sstables_upgrade_started"),
            "SSTable rewrite started; coordinated data recovery requires operator review",
        )
        # Never restore a file/link that has since been changed by another actor.
        for name, record in reversed(list(self.state["files"].items())):
            path = Path(name)
            if (
                record["exists"]
                and path.is_file()
                and hashlib.sha256(path.read_bytes()).hexdigest() == record["sha256"]
            ):
                continue
            if not record["exists"] and not path.exists():
                continue
            require(
                path.is_file()
                and not path.is_symlink()
                and hashlib.sha256(path.read_bytes()).hexdigest()
                == record.get("owned_sha256"),
                "Drift blocks automatic file rollback",
            )
            if record["exists"]:
                atomic(path, base64.b64decode(record["content"]), record)
            else:
                path.unlink()
        for name, record in reversed(list(self.state["links"].items())):
            path = Path(name)
            require(
                path.is_symlink() and str(path.resolve()) == record["after"],
                "Runtime link drift blocks rollback",
            )
            path.unlink()
            before = record["before"]
            if "target" in before:
                path.symlink_to(before["target"], target_is_directory=True)
            else:
                os.replace(before["directory"], path)
        self.ctx.cache.clear()
        self.run(["systemctl", "daemon-reload"])
        if self.state.get("time_service"):
            self.run(["systemctl", "restart", self.state["time_service"]])
        cassandra_files = any(
            name == str(YAML)
            or "/etc/cassandra/logback" in name
            or "/cassandra.service.d/" in name
            for name in self.state["files"]
        )
        if not cassandra_files and not self.state["links"] and not self.stopped:
            return
        if not self.state["files"] and not self.state["links"] and not self.stopped:
            return
        if self.stopped:
            self.start()
        else:
            self.run(["systemctl", "restart", "cassandra"], timeout=180)
            healthy(self.ctx)


# Chuẩn bị, thực thi và hậu kiểm các thao tác remediation trên node.
def perform(request, ctx):
    require(
        request.get("signed_approval_verified") is True
        or all(a["control_id"] in {"4.1", "4.2"} for a in request["actions"]),
        "Sensitive remediation requires a trusted signed approval",
    )
    require(
        datetime.now(timezone.utc)
        < datetime.fromisoformat(
            request["approval_expires_at_utc"].replace("Z", "+00:00")
        ),
        "Approval expired",
    )
    current = inspect(ctx)
    require(current == request["expected"], "Node drifted after plan")
    from cis_lab import fault_cql

    fault_cql.allow_remediation(ctx, current, request["actions"])
    ctx.request["expected_cluster"] = current["role_state"]["cluster_name"]
    if any(a["control_id"] in {"1.2", "1.4", "5.1"} for a in request["actions"]):
        healthy(ctx)
    from cis_lab import node_mutations as faults

    active = faults.BASE / "active.json"
    require(
        not active.exists()
        or all(a["control_id"] in {"4.1", "4.2"} for a in request["actions"]),
        "Finish or recover the active logging/audit fault before other remediation",
    )
    tx = Transaction(ctx, request)
    actions = request["actions"]
    operations = []
    try:
        for action in actions:
            cid = action["control_id"]
            module = importlib.import_module(
                "controls.cis_" + cid.replace(".", "_") + ".remediation"
            )
            if cid == "4.1":
                prepared = module.prepare(ctx, action["parameters"])
                tx.runtime_updates.update(prepared["runtime_levels"])
                operations.extend(
                    {"type": "file", "path": path, "content": data}
                    for path, data in prepared["files"].items()
                )
            elif cid == "4.2":
                operations.append(
                    {
                        "type": "yaml",
                        "owner": "TV4",
                        "values": {
                            "audit_logging_options": {
                                **ctx.config().get("audit_logging_options", {}),
                                "enabled": True,
                            }
                        },
                        "remove": [],
                    }
                )
            else:
                operations.extend(
                    module.prepare(
                        ctx,
                        action["parameters"],
                        options(tx.inputs, cid, request.get("target"), ctx.variables),
                    )
                )
        final_config = deepcopy(ctx.config())
        for operation in operations:
            if operation["type"] == "yaml":
                final_config.update(operation["values"])
        require(
            cql.probe.auth_name(final_config, "authorizer", "AllowAllAuthorizer")
            != "CassandraAuthorizer"
            or cql.probe.auth_name(
                final_config, "authenticator", "AllowAllAuthenticator"
            )
            == "PasswordAuthenticator",
            "Enable 2.1 before or together with 2.2",
        )
        if any(op["type"] in {"yaml", "file", "service_account"} for op in operations):
            tx.stop()
        for index, operation in enumerate(operations):
            tx.state["operation_index"] = index
            tx.persist()
            kind = operation["type"]
            if kind == "yaml":
                tx.yaml(
                    operation["owner"], operation["values"], operation.get("remove", [])
                )
            elif kind == "file":
                tx.write(operation["path"], operation["content"])
            elif kind in {"identity", "service_account", "time_sync", "release"}:
                from cis_lab import remediation_platform as platform

                {
                    "identity": platform.identity,
                    "service_account": platform.service_account,
                    "time_sync": platform.time_sync,
                    "release": platform.release,
                }[kind](tx, operation)
            elif kind == "cql":
                tx.start()
                cql.execute(tx, operation)
            elif kind == "tls":
                from cis_lab import remediation_tls

                remediation_tls.apply(tx, operation)
            else:
                raise ValueError("Unknown backend operation")
        tx.start()
        ctx.cache.clear()
        for action in actions:
            cid = action["control_id"]
            if cid == "5.1" and request.get("tls_phase") != "enforce":
                continue
            module = importlib.import_module(
                "controls.cis_" + cid.replace(".", "_") + ".audit"
            )
            import time

            deadline = time.monotonic() + 45
            while True:
                ctx.cache.clear()
                outcome = module.evaluate(module.collect(ctx), request["policy"])
                if (
                    outcome.status == "PASS"
                    or cid not in {"3.1", "3.2", "3.3", "3.7", "3.8"}
                    or time.monotonic() >= deadline
                ):
                    break
                time.sleep(2)
            require(
                outcome.status == "PASS", "Postcondition not verified for CIS " + cid
            )
        import time

        deadline = time.monotonic() + 60
        while True:
            try:
                after = inspect(ctx)
                break
            except Exception:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(2)
        assert_preserved(current["protected"], after["protected"])
        if active.exists():
            fault_id = json.loads(active.read_text())["id"]
            require(
                re.fullmatch(r"[0-9a-f]{32}", fault_id), "Invalid active fault journal"
            )
            folder = faults.BASE / fault_id
            state = json.loads((folder / "state.json").read_text())
            for path in state["allowed_hashes"]:
                state["allowed_hashes"][path].append(
                    hashlib.sha256(Path(path).read_bytes()).hexdigest()
                )
            logging_fixed = all(
                after["runtime_levels"].get(name) != "OFF"
                for name in state["changed_loggers"]
            )
            audit_fixed = (
                not any(p.endswith("cassandra.yaml") for p in state["files"])
                or ctx.config().get("audit_logging_options", {}).get("enabled") is True
            )
            if logging_fixed and audit_fixed:
                state["phase"] = "REMEDIATED"
                active.unlink()
            faults.write_state(folder, state)
        fault_cql.reconcile(ctx)
        if request.get("tls_phase") in {None, "enforce"}:
            tx.state["phase"] = "APPLIED"
        else:
            tx.state["phase"] = "TLS_INTERMEDIATE_VERIFIED"
        tx.persist()
        return {
            "changed": True,
            "transaction": tx.identifier,
            "controls": [a["control_id"] for a in actions],
            "next_credentials": tx.next_credentials,
            "protected_access_preserved": True,
            "recovery_used": False,
            "phase": tx.state["phase"],
            "after": after,
        }
    except BaseException as error:
        tx.state["failure_type"] = type(error).__name__
        tx.state["phase"] = "RECOVERY_REQUIRED"
        tx.persist()
        try:
            tx.rollback_files()
            if tx.state["irreversible_effects"]:
                tx.state["phase"] = "FILES_RESTORED_REVIEW_SIDE_EFFECTS"
            else:
                tx.state["phase"] = "ROLLED_BACK"
        except BaseException:
            tx.state["phase"] = "RECOVERY_REQUIRED"
        tx.persist()
        raise RuntimeError("REMEDIATION_FAILED_INSPECT_PRIVATE_JOURNAL") from None


# Định tuyến inspect, execute và status của giao dịch remediation.
def dispatch(request, ctx):
    with locked():
        if request["operation"] == "status-general":
            identifier = request["transaction"]
            require(
                re.fullmatch(r"[0-9a-f]{32}", identifier), "Invalid journal identifier"
            )
            state = json.loads((BASE / identifier / "state.json").read_text())
            return {
                k: state.get(k)
                for k in (
                    "id",
                    "phase",
                    "operation_index",
                    "failure_type",
                    "last_command",
                    "events",
                    "started_at",
                )
            }
        if request["operation"] == "inspect-general":
            return inspect(ctx)
        if request["operation"] == "execute-general":
            return perform(request, ctx)
        raise ValueError("Unknown general remediation operation")
