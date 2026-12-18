"""Linux service identity, synchronization and reviewed side-by-side releases."""

import grp
import pwd
import os
import re
import shutil
import tarfile
import hashlib
import urllib.request
from pathlib import Path
from cis_lab.remediation_support import require, PROTECTED_LINUX


# Tạo hoặc kiểm tra user/group dịch vụ mà không đổi user thành viên.
def identity(tx, operation):
    user, group = operation["user"], operation["group"]
    uid, gid = operation["uid"], operation["gid"]
    require(
        user not in PROTECTED_LINUX and uid > 0 and gid > 0,
        "Protected service identity",
    )
    try:
        account = pwd.getpwnam(user)
        require(
            account.pw_uid == uid, "Existing account UID differs from the reviewed plan"
        )
    except KeyError:
        try:
            pwd.getpwuid(uid)
        except KeyError:
            pass
        else:
            raise ValueError("Reviewed UID is already allocated")
        account = None
    try:
        team = grp.getgrnam(group)
        require(team.gr_gid == gid, "Existing group GID differs from the reviewed plan")
    except KeyError:
        try:
            grp.getgrgid(gid)
        except KeyError:
            pass
        else:
            raise ValueError("Reviewed GID is already allocated")
        tx.run(["groupadd", "--gid", str(gid), group])
        tx.record("GROUP_CREATED", group=group)
    if account is None:
        tx.run(
            [
                "useradd",
                "--uid",
                str(uid),
                "--gid",
                group,
                "--create-home",
                "--shell",
                "/bin/bash",
                user,
            ]
        )
        tx.record("SERVICE_USER_CREATED", user=user)
    elif gid not in os.getgrouplist(user, account.pw_gid):
        tx.run(["usermod", "--append", "--groups", group, user])
        tx.record("SERVICE_GROUP_MEMBERSHIP_ADDED", user=user, group=group)


# Đặt danh tính systemd và loại bỏ đặc quyền dịch vụ được chỉ định.
def service_account(tx, operation):
    user, group = operation["user"], operation["group"]
    require(user not in PROTECTED_LINUX, "Protected Linux user")
    for team in ("sudo", "wheel", "docker", "lxd", "disk"):
        try:
            record = grp.getgrnam(team)
        except KeyError:
            continue
        if user in record.gr_mem:
            tx.run(["gpasswd", "--delete", user, team])
            tx.record("SERVICE_PRIVILEGED_GROUP_REMOVED", user=user, group=team)
    for name in operation["sudoers_files"]:
        path = Path(name)
        require(
            not path.is_symlink() and path.is_file(), "Invalid service sudoers file"
        )
        original = path.read_text()
        blocks = []
        pending = ""
        for line in original.splitlines(keepends=True):
            pending += line
            if line.rstrip().endswith("\\"):
                continue
            if not re.match(r"^\s*" + re.escape(user) + r"\s+", pending):
                blocks.append(pending)
            pending = ""
        require(not pending, "Ambiguous multiline sudoers entry")
        candidate = "".join(blocks)
        staged = tx.folder / ("sudoers-" + str(len(tx.state["files"])))
        staged.write_text(candidate)
        staged.chmod(0o600)
        tx.run(["visudo", "--check", "--file", str(staged)])
        tx.write(path, candidate.encode())
    override = Path("/etc/systemd/system/cassandra.service.d/90-cis-service.conf")
    tx.mkdir(override.parent, mode=0o755)
    tx.write(
        override,
        (
            "[Service]\nUser="
            + user
            + "\nGroup="
            + group
            + "\nCapabilityBoundingSet=\nAmbientCapabilities=\n"
        ).encode(),
        mode=0o644,
    )
    tx.run(["systemctl", "daemon-reload"])
    account = pwd.getpwnam(user)
    team = grp.getgrnam(group)
    paths = []
    for base in (Path("/var/lib/cassandra"), Path("/var/log/cassandra")):
        require(
            base.is_dir() and not base.is_symlink(),
            "Expected service data/log directory",
        )
        paths += [base, *base.rglob("*")]
    require(
        not any(p.is_symlink() for p in paths),
        "Review service data symlinks before ownership changes",
    )
    for path in paths:
        info = path.stat()
        if (info.st_uid, info.st_gid) != (account.pw_uid, team.gr_gid):
            tx.state.setdefault("ownership", {})[str(path)] = [info.st_uid, info.st_gid]
            tx.persist()
            os.chown(path, account.pw_uid, team.gr_gid)
    tx.record("SERVICE_IDENTITY_CONFIGURED", user=user, group=group)


# Cấu hình Chrony/timesyncd và đợi trạng thái đồng bộ thật.
def time_sync(tx, operation):
    service = operation["service"]
    require(service in {"chrony", "systemd-timesyncd"}, "Invalid time service")
    tx.state["time_service"] = service
    tx.persist()
    # Package replacement/removals are never silently authorized.
    tx.run(
        [
            "apt-get",
            "install",
            "--yes",
            "--no-remove",
            "--no-install-recommends",
            service,
        ],
        timeout=600,
    )
    tx.record("TIME_PACKAGE_INSTALLED", service=service)
    if operation.get("servers"):
        if service == "chrony":
            path = Path("/etc/chrony/chrony.conf")
            base = path.read_text()
            lines = []
            for line in base.splitlines():
                if not re.match("^\\s*(?:server|pool)\\s+", line):
                    lines.append(line)
            candidate = (
                "\n".join(lines)
                + "\n"
                + "".join(
                    "server " + host + " iburst\n" for host in operation["servers"]
                )
            )
            tx.write(path, candidate.encode())
        else:
            folder = Path("/etc/systemd/timesyncd.conf.d")
            tx.mkdir(folder, mode=0o755)
            tx.write(
                folder / "90-cis-time.conf",
                (
                    "[Time]\nNTP=" + " ".join(operation["servers"]) + "\nFallbackNTP=\n"
                ).encode(),
                mode=0o644,
            )
    tx.run(["systemctl", "enable", "--now", service])
    if operation.get("servers"):
        tx.run(["systemctl", "restart", service])
    if service == "chrony":
        tx.run(["chronyc", "waitsync", "60"], timeout=150)
    else:
        tx.run(["timedatectl", "set-ntp", "true"])
        import time

        end = time.monotonic() + 120
        while time.monotonic() < end:
            if (
                tx.run(
                    ["timedatectl", "show", "--property=NTPSynchronized", "--value"]
                ).strip()
                == "yes"
            ):
                break
            time.sleep(2)
        else:
            raise ValueError("Time synchronization was not verified")


class HTTPSOnly(urllib.request.HTTPRedirectHandler):
    # Chỉ cho phép redirect tải artifact tiếp tục dùng HTTPS.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        require(newurl.startswith("https://"), "Release redirect must remain HTTPS")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


# Tải qua HTTPS và xác minh SHA256 trước khi dùng artifact.
def fetch_artifact(tx, artifact):
    target = tx.folder / "release.tar.gz"
    digest = hashlib.sha256()
    size = 0
    opener = urllib.request.build_opener(HTTPSOnly())
    with (
        opener.open(artifact["url"], timeout=30) as incoming,
        target.open("xb") as output,
    ):
        while block := incoming.read(1024 * 1024):
            size += len(block)
            require(
                size <= 1024 * 1024 * 1024, "Release archive exceeds the supported size"
            )
            digest.update(block)
            output.write(block)
    target.chmod(0o600)
    require(digest.hexdigest() == artifact["sha256"], "Release SHA256 mismatch")
    return target


# Giải nén an toàn, từ chối đường dẫn thoát và file đặc biệt.
def extract_release(archive, destination):
    destination = Path(destination).resolve()
    destination.mkdir(mode=0o755, parents=True, exist_ok=False)
    with tarfile.open(archive, "r:*") as bundle:
        members = bundle.getmembers()
        require(
            sum(m.size for m in members) < 8 * 1024**3,
            "Expanded release exceeds supported size",
        )
        for member in members:
            path = (destination / member.name).resolve()
            require(
                not Path(member.name).is_absolute()
                and path.is_relative_to(destination),
                "Release path escapes staging",
            )
            require(
                member.isfile() or member.isdir() or member.issym() or member.islnk(),
                "Special files are not accepted in releases",
            )
            require(
                not member.mode & 0o6000, "Setuid/setgid release files are not accepted"
            )
            if member.issym() or member.islnk():
                link = (
                    path.parent / member.linkname
                    if member.issym()
                    else destination / member.linkname
                ).resolve()
                require(
                    not Path(member.linkname).is_absolute()
                    and link.is_relative_to(destination),
                    "Release link escapes staging",
                )
            # Recheck immediately before each extraction: earlier links cannot redirect writes.
            require(
                (destination / member.name).resolve().is_relative_to(destination),
                "Archive link traversal",
            )
            member.uid = member.gid = 0
            member.uname = member.gname = "root"
            member.mode &= ~0o022
            import sys

            if sys.version_info >= (3, 12):
                bundle.extract(
                    member, path=destination, filter=tarfile.fully_trusted_filter
                )
            else:
                bundle.extract(member, path=destination)
    folders = list(destination.iterdir())
    require(
        len(folders) == 1 and folders[0].is_dir() and not folders[0].is_symlink(),
        "Expected one vendor release directory",
    )
    return folders[0]


# Sao lưu gói cũ rồi cài đúng revision Python đã duyệt.
def python_packages(tx, operation):
    from config.render import load_mapping

    require(
        "ID=ubuntu" in Path("/etc/os-release").read_text()
        and "22.04" in Path("/etc/os-release").read_text(),
        "Python distro backend requires Ubuntu 22.04",
    )
    packages = operation["packages"]
    saved = tx.folder / "python-package-backups"
    saved.mkdir(mode=0o700)
    installed = {}
    for name, version in packages.items():
        old = tx.run(["dpkg-query", "--show", "--showformat=${Version}", name]).strip()
        installed[name] = old
        tx.run(["dpkg", "--compare-versions", version, "ge", old])
        tx.run(["apt-get", "download", name + "=" + old], cwd=saved, timeout=300)
    require(
        len(list(saved.glob("*.deb"))) == len(packages),
        "Previous package versions must be recoverable before upgrading",
    )
    simulation = tx.run(
        [
            "apt-get",
            "--simulate",
            "--no-remove",
            "install",
            *[n + "=" + v for n, v in sorted(packages.items())],
        ],
        timeout=120,
    )
    require(
        not any(line.startswith("Remv ") for line in simulation.splitlines()),
        "Package plan removes software",
    )
    tx.record("PYTHON_PACKAGE_BACKUPS_READY", versions=installed)
    tx.state["python_packages"] = {"before": installed, "backup": str(saved)}
    tx.persist()
    tx.run(
        [
            "apt-get",
            "install",
            "--yes",
            "--no-remove",
            "--no-install-recommends",
            *[n + "=" + v for n, v in sorted(packages.items())],
        ],
        timeout=900,
    )
    for name, expected in packages.items():
        require(
            tx.run(["dpkg-query", "--show", "--showformat=${Version}", name]).strip()
            == expected,
            "Python package postcondition failed",
        )
    actual = tx.run([operation["executable"], "--version"]).strip().split()[-1]
    require(
        actual == operation["version"], "Python runtime does not match reviewed target"
    )
    tx.record("PYTHON_PACKAGES_VERIFIED")


# Triển khai bản Java/Cassandra được duyệt và kiểm runtime sau đổi.
def release(tx, operation):
    if operation["kind"] == "python_packages":
        return python_packages(tx, operation)
    kind = operation["kind"]
    version = operation["version"]
    require(kind in {"java_release", "cassandra_release"}, "Invalid release operation")
    require(
        (kind == "java_release" and version.startswith("1.8.0_"))
        or (kind == "cassandra_release" and version.startswith("4.0.")),
        "Release family is outside the authorized baseline",
    )
    if kind == "cassandra_release":
        config = tx.ctx.config()
        roots = [
            *config.get("data_file_directories", ["/var/lib/cassandra/data"]),
            config.get("commitlog_directory", "/var/lib/cassandra/commitlog"),
            config.get("saved_caches_directory", "/var/lib/cassandra/saved_caches"),
        ]
        require(
            all(
                Path(p).resolve().is_relative_to(Path("/var/lib/cassandra").resolve())
                for p in roots
            ),
            "Custom data paths require a reviewed backup extension",
        )
        require(
            all(
                Path(p).is_dir() and not Path(p).is_symlink()
                for p in ("/var/lib/cassandra", "/etc/cassandra")
            ),
            "Review data/config directory symlinks before upgrading",
        )
    archive = fetch_artifact(tx, operation["artifact"])
    stage = Path("/opt/cis-lab/releases") / (kind + "-" + tx.identifier)
    binary = extract_release(archive, stage)
    if kind == "java_release":
        from cis_lab.probes.platform import java_facts

        require(
            java_facts(str(binary / "bin/java"))["version"] == version,
            "Java archive runtime version mismatch",
        )
        tx.stop(drain=True)
        tx.switch_link(Path("/opt/temurin8"), binary)
    else:
        # Cassandra's own offline binary is checked before stopping the running node.
        output = tx.run([str(binary / "bin/cassandra"), "-v"])
        require(version in output.split(), "Cassandra archive runtime version mismatch")
        tx.stop(drain=True)
        snapshot = tx.folder / "cassandra-data-and-config.tar"
        total = sum(
            p.stat().st_size
            for base in (Path("/var/lib/cassandra"), Path("/etc/cassandra"))
            for p in base.rglob("*")
            if p.is_file() and not p.is_symlink()
        )
        require(
            shutil.disk_usage(tx.folder).free > total * 1.1,
            "Insufficient free space for the CIS data/config backup",
        )
        tx.run(
            [
                "tar",
                "--acls",
                "--xattrs",
                "--numeric-owner",
                "-cpf",
                str(snapshot),
                "--",
                "/var/lib/cassandra",
                "/etc/cassandra",
            ],
            timeout=3600,
        )
        snapshot.chmod(0o600)
        tx.record("CASSANDRA_DATA_CONFIG_BACKUP_READY", path=str(snapshot))
        tx.switch_link(Path("/opt/cassandra"), binary)
    tx.start()
    if kind == "java_release":
        tx.ctx.cache.clear()
        require(
            tx.ctx.fact("java")["version"] == version,
            "Running JVM does not match the reviewed release",
        )
    else:
        require(
            tx.ctx.command(["/opt/cassandra/bin/nodetool", "version"]).strip()
            == "ReleaseVersion: " + version,
            "Running Cassandra does not match the reviewed release",
        )
        tx.state["sstables_upgrade_started"] = True
        tx.persist()
        tx.run(["/opt/cassandra/bin/nodetool", "upgradesstables"], timeout=3600)
        errors = tx.run(
            [
                "journalctl",
                "-u",
                "cassandra",
                "--since",
                tx.state["started_at"],
                "--priority=err",
                "--no-pager",
            ]
        )
        require(
            not errors.strip() or errors.strip() == "-- No entries --",
            "Review Cassandra startup errors before completing upgrade",
        )
    tx.record("RUNNING_RELEASE_VERIFIED", kind=kind, version=version)
