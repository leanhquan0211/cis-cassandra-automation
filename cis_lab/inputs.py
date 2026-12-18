"""Validated inventory, private credentials and stable input fingerprints."""

import hashlib
import json
import os
from pathlib import Path
import re
from config.render import load_mapping


# Tính SHA256 nội dung file để phát hiện đầu vào bị thay đổi.
def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# Lập danh sách hash source, benchmark và schema đang dùng.
def source_manifest():
    root = Path(__file__).resolve().parents[1]
    paths = (
        list((root / "controls").rglob("*.py"))
        + list((root / "controls").rglob("CIS.md"))
        + list((root / "controls").rglob("review.yml"))
    )
    paths += list((root / "cis_lab").rglob("*.py")) + list(
        (root / "schemas").glob("*.json")
    )
    paths += [root / "config/render.py"]
    return {
        p.relative_to(root).as_posix(): digest(p)
        for p in sorted(set(paths))
        if p.is_file()
    }


# Đọc topology, ghép biến và kiểm tra phạm vi node được chọn.
def nodes_from_inventory(path, limit=None):
    document = load_mapping(path)
    nodes = document["all"]["children"]["cassandra_nodes"]["hosts"]
    if not isinstance(nodes, dict) or not nodes:
        raise ValueError("Missing Cassandra nodes")
    shared = document["all"].get("vars", {})
    if limit:
        chosen = limit.split(",")
    else:
        chosen = list(nodes)
    if (
        not chosen
        or any(name not in nodes for name in chosen)
        or len(set(chosen)) != len(chosen)
    ):
        raise ValueError("Invalid node selection")
    result = {}
    for name in chosen:
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", name):
            raise ValueError("Invalid node alias")
        values = {**shared, **nodes[name]}
        if not isinstance(values.get("ansible_host"), str) or not isinstance(
            values.get("ansible_user"), str
        ):
            raise ValueError("Missing node SSH identity/address")
        result[name] = values
    return document, result, len(chosen) == len(nodes)


# Đọc credential riêng và từ chối tùy chọn bỏ xác minh TLS.
def load_credentials(path):
    if not path:
        return {}
    with Path(path).expanduser().open() as stream:
        if os.name != "nt" and os.fstat(stream.fileno()).st_mode & 0o077:
            raise ValueError("Credentials must be private")
        value = json.load(stream)
    if not isinstance(value, dict) or any(
        not isinstance(value.get(k), str) or not value[k]
        for k in ("username", "password")
    ):
        raise ValueError("Invalid credentials")
    for kind in ("tls", "internode_tls"):
        if kind in value:
            tls = value[kind]
            if (
                not isinstance(tls, dict)
                or set(tls) - {"ca_file", "cert_file", "key_file"}
                or bool(tls.get("cert_file")) != bool(tls.get("key_file"))
            ):
                raise ValueError("Invalid verified TLS inputs")
    return value


# Ghi JSON riêng tư, mặc định không ghi đè file đã có.
def write_json(path, value, *, new=True):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x" if new else "w", encoding="utf-8") as stream:
        if os.name != "nt":
            os.fchmod(stream.fileno(), 0o600)
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
