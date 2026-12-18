"""Strict SSH transport. No credentials or node config in command arguments."""

import base64
import hashlib
import io
import json
from pathlib import Path
import shlex
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REMOTE = """import base64,hashlib,io,json,pathlib,sys,tempfile,zipfile
request=json.load(sys.stdin)
payload=base64.b64decode(request.pop("source_bundle"),validate=True)
if hashlib.sha256(payload).hexdigest()!=request.pop("source_sha256"):raise ValueError("SOURCE_MISMATCH")
with tempfile.TemporaryDirectory(prefix="cis-controls-") as directory:
    base=pathlib.Path(directory)
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        for name in archive.namelist():
            target=(base/name).resolve()
            if not target.is_relative_to(base.resolve()):raise ValueError("INVALID_BUNDLE_PATH")
        archive.extractall(base)
    sys.path.insert(0,directory)
    from cis_lab.node_entry import run
    try:print(json.dumps({"ok":True,"data":run(request)},default=str))
    except Exception as error:
        print(json.dumps({"ok":False,"error":type(error).__name__}))
        sys.exit(1)
"""


class TransportError(ValueError):
    pass


# Đóng gói source cần gửi, không kèm credential hay private key.
def source_bundle():
    paths = list((ROOT / "controls").rglob("*.py"))
    paths += list((ROOT / "cis_lab/probes").glob("*.py"))
    paths += list((ROOT / "cis_lab").glob("remediation_*.py"))
    paths += [
        ROOT / "cis_lab" / name
        for name in (
            "__init__.py",
            "model.py",
            "registry.py",
            "control_utils.py",
            "collection.py",
            "node_entry.py",
            "node_mutations.py",
            "fault_cql.py",
        )
        if (ROOT / "cis_lab" / name).is_file()
    ]
    paths += [ROOT / "config/render.py"]
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            zipfile.ZipInfo("config/__init__.py", (1980, 1, 1, 0, 0, 0)), ""
        )
        for path in sorted(set(paths)):
            info = zipfile.ZipInfo(
                path.relative_to(ROOT).as_posix(), (1980, 1, 1, 0, 0, 0)
            )
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, path.read_bytes())
    return memory.getvalue()


class SSHTransport:
    # Giữ topology, danh tính SSH và tùy chọn của transport.
    def __init__(
        self,
        nodes,
        *,
        credentials=None,
        become=False,
        ssh_config=None,
        timeout=120,
        service_user="cassandra",
        service_group="cassandra",
    ):
        self.nodes = nodes
        self.credentials = credentials or {}
        self.become = become
        self.ssh_config = ssh_config
        self.timeout = timeout
        self.service_user = service_user
        self.service_group = service_group
        self.bundle = source_bundle()

    # Gửi yêu cầu qua SSH stdin, giữ host verification và kiểm phản hồi.
    def request(self, target, operation="collect", **fields):
        node = self.nodes[target]
        request = {
            "target": target,
            "operation": operation,
            "variables": node,
            "credentials": self.credentials,
            "service_user": self.service_user,
            "service_group": self.service_group,
            **fields,
            "source_sha256": hashlib.sha256(self.bundle).hexdigest(),
            "source_bundle": base64.b64encode(self.bundle).decode(),
        }
        python = node.get("audit_python", "/opt/cis-lab/venv/bin/python")
        command = (
            ("sudo -n " if self.become else "")
            + shlex.quote(python)
            + " -c "
            + shlex.quote(REMOTE)
        )
        args = [
            "ssh",
            "-T",
            "-o",
            "BatchMode=yes",
            "-o",
            "StrictHostKeyChecking=yes",
            "-o",
            "ConnectTimeout=10",
        ]
        if self.ssh_config:
            args += ["-F", str(Path(self.ssh_config).expanduser()), target]
        else:
            args += [
                "-l",
                node["ansible_user"],
                "-p",
                str(node.get("ansible_port", 22)),
            ]
            if node.get("ansible_ssh_private_key_file"):
                args += [
                    "-i",
                    str(Path(node["ansible_ssh_private_key_file"]).expanduser()),
                ]
            args += [node["ansible_host"]]
        result = subprocess.run(
            args + [command],
            input=json.dumps(request),
            text=True,
            capture_output=True,
            timeout=self.timeout,
        )
        try:
            value = json.loads(result.stdout)
            if result.returncode or value.get("ok") is not True:
                raise TransportError("NODE_OPERATION_FAILED")
            data = value["data"]
            if not isinstance(data, dict):
                raise TransportError("INVALID_NODE_RESPONSE")
            if operation == "collect" and (
                not isinstance(data.get("observations"), dict)
                or not isinstance(data.get("metadata"), dict)
            ):
                raise TransportError("INVALID_COLLECTION_RESPONSE")
            return data
        except (ValueError, KeyError):
            raise TransportError("SSH_OR_NODE_OPERATION_FAILED") from None
