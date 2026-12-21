"""Các phép thu thập hệ điều hành dùng trong context của node.

Each probe produces {ok: bool, data: object} or {ok: false, error: TYPE}.
Raw stderr, environment and process arguments never leave the node.
"""

import grp
import os
from pathlib import Path
import pwd
import re
import shlex
import subprocess


class ProbeError(Exception):
    pass


# Chạy lệnh chỉ đọc có timeout và không đưa stderr thô vào lỗi.
def command(argv, timeout=15, env_overrides=None):
    env = dict(os.environ, LC_ALL="C", LANG="C", **(env_overrides or {}))
    proc = subprocess.run(
        argv, capture_output=True, text=True, timeout=timeout, env=env
    )
    if proc.returncode:
        raise ProbeError("COMMAND_FAILED")
    return proc.stdout + proc.stderr


# Đóng gói dữ liệu hoặc loại lỗi để collector không giả kết quả đạt.
def probe(function):
    try:
        return {"ok": True, "data": function()}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "TIMEOUT"}
    except (OSError, ValueError, KeyError, ProbeError) as exc:
        return {
            "ok": False,
            "error": str(exc) if isinstance(exc, ProbeError) else type(exc).__name__,
        }


# Đọc nhận dạng hệ điều hành.
def os_facts():
    values = {}
    for line in Path("/etc/os-release").read_text().splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            parsed = shlex.split(value)
            if parsed:
                values[key] = parsed[0]
            else:
                values[key] = ""
    if not values["ID"] or not values["VERSION_ID"]:
        raise ProbeError("UNPARSEABLE_OS_RELEASE")
    return {"id": values["ID"], "version_id": values["VERSION_ID"]}


# Đọc user/group dịch vụ và UID/GID thực tế.
def account_facts(user, group):
    try:
        account = pwd.getpwnam(user)
        team = grp.getgrnam(group)
    except KeyError:
        return {"exists": False}
    return {
        "exists": True,
        "user": account.pw_name,
        "uid": account.pw_uid,
        "gid": account.pw_gid,
        "group": team.gr_name,
        "group_gid": team.gr_gid,
        "shell": account.pw_shell,
    }


# Đọc systemd và danh tính thật của tiến trình dịch vụ.
def service_facts(unit):
    text = command(
        [
            "systemctl",
            "show",
            unit,
            "--no-pager",
            "--property=LoadState,ActiveState,User,Group,MainPID",
        ]
    )
    props = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
    if props.get("LoadState") in {"not-found", "masked"}:
        return {"active": False, "unit_user": "", "unit_group": "", "pid": 0}
    if props.get("LoadState") != "loaded":
        raise ProbeError("UNPARSEABLE_OR_BROKEN_SYSTEMD_UNIT")
    data = {
        "active": props["ActiveState"] == "active",
        "unit_user": props["User"],
        "unit_group": props["Group"],
        "pid": int(props["MainPID"]),
    }
    if data["active"] and data["pid"] > 0:
        root = Path("/proc") / str(data["pid"])
        status = dict(
            line.split(":", 1)
            for line in (root / "status").read_text().splitlines()
            if ":" in line
        )
        data.update(
            uid=int(status["Uid"].split()[1]),
            gid=int(status["Gid"].split()[1]),
            exe=os.readlink(root / "exe"),
            is_cassandra=b"org.apache.cassandra.service.CassandraDaemon"
            in (root / "cmdline").read_bytes().split(b"\0"),
        )
    return data


# Phân tích phiên bản JVM từ executable được chỉ định.
def java_facts(executable):
    output = command([executable, "-version"])
    match = re.search(r'version "([^"]+)"', output)
    if not match:
        raise ProbeError("UNPARSEABLE_JAVA_VERSION")
    return {
        "version": match[1],
        "vendor": "Temurin" if "Temurin" in output else "other",
        "executable": executable,
    }


# Đọc Python cùng revision các gói Ubuntu liên quan.
def python_facts(executable):
    output = command([executable, "--version"])
    match = re.fullmatch(r"Python (\d+\.\d+\.\d+)\s*", output)
    if not match:
        raise ProbeError("UNPARSEABLE_PYTHON_VERSION")
    data = {"version": match[1], "executable": os.path.realpath(executable)}
    # Ubuntu backports fixes without changing the upstream 3.10.12 string.
    # Keep a failed package probe explicit; it must never count as patched.
    try:
        packages = (
            "python3.10",
            "python3.10-minimal",
            "libpython3.10-minimal",
            "libpython3.10-stdlib",
        )
        output = command(
            [
                "dpkg-query",
                "-W",
                "-f=${binary:Package}\t${Version}\t${Status}\n",
                *packages,
            ]
        )
        versions = {}
        for line in output.splitlines():
            name, version, status = line.split("\t")
            name = name.split(":", 1)[0]
            if name not in packages or status != "install ok installed" or not version:
                raise ProbeError("UNEXPECTED_PYTHON_PACKAGE_STATE")
            versions[name] = version
        if set(versions) != set(packages):
            raise ProbeError("INCOMPLETE_PYTHON_PACKAGE_EVIDENCE")
        owner = command(["dpkg-query", "-S", data["executable"]]).strip()
        if owner != "python3.10-minimal: " + data["executable"]:
            raise ProbeError("PYTHON_EXECUTABLE_NOT_OWNED_BY_EXPECTED_PACKAGE")
        data["ubuntu_packages"] = {
            "ok": True,
            "versions": versions,
            "executable_owner": "python3.10-minimal",
        }
    except (OSError, ValueError, ProbeError, subprocess.SubprocessError):
        data["ubuntu_packages"] = {
            "ok": False,
            "error": "PYTHON_PACKAGE_EVIDENCE_UNAVAILABLE",
        }
    return data


# Lấy phiên bản Cassandra qua nodetool.
def cassandra_facts(nodetool, java_home="/opt/temurin8"):
    output = command([nodetool, "version"], env_overrides={"JAVA_HOME": java_home})
    match = re.fullmatch(r"ReleaseVersion:\s*(\S+)\s*", output)
    if not match:
        raise ProbeError("UNPARSEABLE_CASSANDRA_VERSION")
    return {"version": match[1], "source": "nodetool version"}


# Đọc trạng thái NTP đồng bộ từ timedatectl.
def timedatectl_facts():
    output = command(["timedatectl", "show", "--property=NTPSynchronized", "--value"])
    if output.strip() not in {"yes", "no"}:
        raise ProbeError("UNPARSEABLE_CLOCK_STATE")
    return {
        "synchronized": output.strip() == "yes",
        "offset_ms": None,
        "source": "timedatectl",
    }


# Đọc đồng bộ và độ lệch có dấu từ Chrony.
def clock_facts():
    try:
        output = command(["chronyc", "tracking"])
    except FileNotFoundError:
        return timedatectl_facts()
    fields = dict(
        (k.strip(), v.strip())
        for k, v in (line.split(":", 1) for line in output.splitlines() if ":" in line)
    )
    offset = re.fullmatch(
        r"([0-9.]+) seconds (fast|slow) of NTP time", fields["System time"]
    )
    if not offset:
        raise ProbeError("UNPARSEABLE_CLOCK_OFFSET")
    return {
        "synchronized": fields["Leap status"] == "Normal"
        and int(fields["Stratum"]) > 0,
        "offset_ms": float(offset[1]) * 1000,
        "source": "chrony",
        "reference_id": fields.get("Reference ID"),
    }


# Thu các nhóm thông tin OS, giữ lỗi riêng cho từng nhóm.
def collect(config):
    service = probe(lambda: service_facts(config.get("service", "cassandra.service")))
    # Assess the JVM running Cassandra, not whichever java the SSH login resolves.
    executable = service.get("data", {}).get("exe") or config.get(
        "java", "/opt/temurin8/bin/java"
    )
    return {
        "os": probe(os_facts),
        "account": probe(
            lambda: account_facts(
                config.get("user", "cassandra"), config.get("group", "cassandra")
            )
        ),
        "service": service,
        "java": probe(lambda: java_facts(executable)),
        "python": probe(lambda: python_facts(config.get("python", "/usr/bin/python3"))),
        "cassandra": probe(
            lambda: cassandra_facts(
                config.get("nodetool", "/opt/cassandra/bin/nodetool"),
                str(Path(executable).parent.parent),
            )
        ),
        "clock": probe(
            timedatectl_facts
            if config.get("clock_source") == "timedatectl"
            else clock_facts
        ),
    }
