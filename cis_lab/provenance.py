"""Local operator attestation prevents fixture JSON being relabelled as live.

This authenticates the tool's saved collection context, not a human decision or
an independent CIS certification. The per-operator key stays outside Git.
"""

import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
from cis_lab.inputs import digest, write_json


# Nạp hoặc tạo khóa chứng thực cục bộ ngoài repository.
def key(create=False):
    path = Path.home() / ".config/cis-lab/provenance.key"
    if path.is_symlink():
        raise ValueError("Unsafe provenance key path")
    if not path.exists() and create:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(secrets.token_bytes(32))
    info = path.stat()
    if info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("Provenance key must belong privately to the operator")
    data = path.read_bytes()
    if len(data) != 32:
        raise ValueError("Malformed provenance key")
    return data


# Chuẩn hóa metadata và evidence cần được chứng thực.
def payload(folder, meta):
    evidence = {}
    for p in sorted((Path(folder) / "evidence").glob("*.json")):
        evidence[p.name] = digest(p)
    return json.dumps(
        {"metadata": meta, "evidence": evidence},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode()


# Ký HMAC cho lượt thu thập live của người vận hành.
def attest(folder, meta):
    if meta["source_mode"] != "ssh":
        raise ValueError("Fixtures cannot receive a live attestation")
    tag = hmac.new(key(create=True), payload(folder, meta), hashlib.sha256).hexdigest()
    write_json(
        Path(folder) / "collection-attestation.json",
        {"algorithm": "HMAC-SHA256", "operator_uid": os.getuid(), "tag": tag},
    )


# Kiểm tra chứng thực để không dùng fixture hoặc run bị sửa làm live.
def verify(folder, meta):
    if meta["source_mode"] != "ssh":
        raise ValueError("Expected live SSH provenance")
    value = json.loads((Path(folder) / "collection-attestation.json").read_text())
    expected = hmac.new(key(), payload(folder, meta), hashlib.sha256).hexdigest()
    if value.get("operator_uid") != os.getuid() or not hmac.compare_digest(
        value.get("tag", ""), expected
    ):
        raise ValueError("Live collection attestation is missing or invalid")
