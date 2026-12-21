"""Node-side context. Controls choose observations, transport remains shared."""

from pathlib import Path
import hashlib
import os
import pwd
import grp
import re
import subprocess
from cis_lab.probes import platform, cassandra


class NodeContext:
    # Giữ yêu cầu node và cache dữ liệu trong một lần thu thập.
    def __init__(self, request):
        self.request = request
        self.variables = request.get("variables", {})
        self.cache = {}
        self.user = request.get("service_user", "cassandra")
        self.group = request.get("service_group", "cassandra")

    # Chạy argv với môi trường Java/Cassandra và timeout cố định.
    def command(self, argv, timeout=25):
        return platform.command(
            argv,
            timeout,
            {"JAVA_HOME": "/opt/temurin8", "CASSANDRA_CONF": "/etc/cassandra"},
        )

    # Đọc YAML một lần, từ chối khóa trùng và giữ hash nguồn.
    def config(self):
        if "config" not in self.cache:
            import yaml
            from config.render import UniqueKeyLoader

            raw = Path("/etc/cassandra/cassandra.yaml").read_bytes()
            self.cache["config"] = yaml.load(raw, Loader=UniqueKeyLoader)
            self.cache["loaded_config_sha256"] = hashlib.sha256(raw).hexdigest()
            if not isinstance(self.cache["config"], dict):
                raise ValueError("Invalid Cassandra YAML")
        return self.cache["config"]

    # Đọc danh tính tiến trình và xác minh cấu hình đang được dùng.
    def runtime(self):
        if "runtime" not in self.cache:
            self.cache["runtime"] = cassandra.runtime_config(
                Path("/etc/cassandra/cassandra.yaml")
            )
        return self.cache["runtime"]

    # Lấy một nhóm thông tin OS từ kết quả thu thập dùng chung.
    def fact(self, key):
        if "platform" not in self.cache:
            self.cache["platform"] = platform.collect(
                {
                    "user": self.user,
                    "group": self.group,
                    "python": self.variables.get(
                        "ansible_python_interpreter", "/usr/bin/python3"
                    ),
                    "java": self.variables.get(
                        "platform_java", "/opt/temurin8/bin/java"
                    ),
                    "nodetool": self.variables.get(
                        "cassandra_install_dir", "/opt/cassandra"
                    )
                    + "/bin/nodetool",
                }
            )
        item = self.cache["platform"][key]
        if item.get("ok") is not True:
            raise ValueError("Platform observation failed")
        return item["data"]

    # Thu một loại dữ liệu CQL/mạng và cache cho các tiêu chí dùng lại.
    def shared(self, kind):
        if kind not in self.cache:
            request = {
                **self.request.get("credentials", {}),
                "host": self.variables["ansible_host"],
                "port": self.variables.get("cql_port", 9042),
            }
            function = {
                "roles": cassandra.roles,
                "dc_permissions": cassandra.datacenter_permissions,
                "default_password": cassandra.default_password,
                "network": cassandra.network,
            }[kind]
            if kind in {"roles", "dc_permissions"}:
                self.cache[kind] = function(request, self.config())
            else:
                self.cache[kind] = function(request, self.config(), self.runtime())
        return self.cache[kind]

    # Đọc quyền OS hiệu lực của tiến trình và user dịch vụ.
    def privileges(self):
        service = self.fact("service")
        account = pwd.getpwuid(service["uid"])
        groups = []
        for gid in os.getgrouplist(account.pw_name, account.pw_gid):
            groups.append(grp.getgrgid(gid).gr_name)
        status = Path(f"/proc/{service['pid']}/status").read_text()
        caps = {}
        for key, value in re.findall(
            "^(CapEff|CapPrm|CapAmb):\\s*([0-9a-f]+)$", status, re.M
        ):
            caps[key] = int(value, 16)
        if "CapEff" not in caps:
            raise ValueError("Capability observation missing")
        sudo = subprocess.run(
            ["sudo", "-n", "-l", "-U", account.pw_name],
            capture_output=True,
            text=True,
            timeout=15,
            env={**os.environ, "LC_ALL": "C"},
        )
        sudo_text = sudo.stdout + sudo.stderr
        denied = (
            "not allowed to run sudo" in sudo_text or "may not run sudo" in sudo_text
        )
        grants = [
            line.strip()
            for line in sudo.stdout.splitlines()
            if re.match(r"^\s*\(", line)
        ]
        if sudo.returncode != 0 and not denied:
            raise ValueError("Cannot establish sudo permissions")
        admin_sudo = any(
            re.search(r"\(\s*(?:ALL|root)(?::[^)]*)?\).*\bALL\s*$", line)
            for line in grants
        )
        return {
            "service": service,
            "groups": groups,
            "capabilities": caps,
            "sudo_grants_present": bool(grants),
            "sudo_admin_grant": admin_sudo,
            "sudo_review_complete": True,
        }

    # Ghi danh tính node, nguồn và dấu vết cấu hình đã thu thập.
    def metadata(self):
        result = {}
        for name, path in (
            ("config", Path("/etc/cassandra/cassandra.yaml")),
            ("logback", self.logback_path()),
        ):
            try:
                result[name + "_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            except OSError:
                result[name + "_sha256"] = None
        if (
            self.cache.get("loaded_config_sha256")
            and result["config_sha256"] != self.cache["loaded_config_sha256"]
        ):
            raise ValueError("Configuration changed during node collection")
        result["logback_path"] = str(self.logback_path())
        result["runtime_levels"] = self.cache.get("control:4.1", {}).get("levels")
        if result["runtime_levels"] is not None:
            output = self.command(["/opt/cassandra/bin/nodetool", "getlogginglevels"])
            current = {
                p[0]: p[1].upper()
                for line in output.splitlines()
                if len(p := line.split()) == 2
                and p[1].upper()
                in {"ALL", "TRACE", "DEBUG", "INFO", "WARN", "ERROR", "OFF"}
            }
            if current != result["runtime_levels"]:
                raise ValueError("Logging changed during node collection")
        try:
            result["machine_id"] = Path("/etc/machine-id").read_text().strip()
        except OSError:
            result["machine_id"] = None
        return result

    # Ưu tiên logback-test.xml nếu có, nếu không dùng logback.xml.
    def logback_path(self):
        alternative = Path("/etc/cassandra/logback-test.xml")
        if alternative.is_file():
            return alternative
        else:
            return Path("/etc/cassandra/logback.xml")
