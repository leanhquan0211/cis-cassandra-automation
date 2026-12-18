"""Redact secret fields and common secret-bearing strings before persistence."""

import re

SECRET_KEYS = re.compile(
    r"password|passwd|secret|credential|private.key|salted_hash|access.token", re.I
)


# Che bí mật đệ quy trước khi lưu bằng chứng hoặc hiển thị.
def redact(value):
    if isinstance(value, dict):
        return {
            str(k): "***" if SECRET_KEYS.search(str(k)) else redact(v)
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(v) for v in value]
    if isinstance(value, str):
        value = re.sub(
            r"-----BEGIN [^-]*PRIVATE KEY-----.*?-----END [^-]*PRIVATE KEY-----",
            "***",
            value,
            flags=re.S,
        )
        return re.sub(
            r"""(?i)((?:password|passwd|secret|token)\s*[:=]\s*)(?:"[^"]*"|'[^']*'|[^\s,;]+)""",
            r"\1***",
            value,
        )
    return value
