"""CIS 1.6. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide
import hashlib
import json
from pathlib import Path


# Theo dõi cấu hình nguồn giờ để xác nhận cũ không sống qua thay đổi cấu hình.
def clock_configuration():
    paths = [
        Path(value)
        for value in (
            "/etc/chrony/chrony.conf",
            "/etc/default/chrony",
            "/etc/ntp.conf",
            "/etc/ntpsec/ntp.conf",
            "/etc/systemd/timesyncd.conf",
        )
    ]
    for folder, pattern in (
        ("/etc/chrony/conf.d", "*.conf"),
        ("/etc/chrony/sources.d", "*.sources"),
        ("/etc/systemd/timesyncd.conf.d", "*.conf"),
    ):
        paths.extend(Path(folder).glob(pattern))
    files = {
        str(path): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(set(paths))
        if path.is_file()
    }
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


# Đọc trạng thái đồng bộ giờ từ Chrony hoặc timedatectl.
def collect(ctx):
    data = dict(ctx.fact("clock"))
    try:
        data["clock_config_sha256"] = clock_configuration()
    except OSError as error:
        data["review_context_error"] = type(error).__name__
    return data


# Kiểm tra đã đồng bộ giờ, không thêm ngưỡng lệch giờ của lab.
def evaluate(data, policy):
    # CIS specifies synchronization, not a project-specific 100 ms threshold.
    if type(data.get("synchronized")) is not bool:
        raise ValueError("Missing synchronization state")
    return decide(
        data["synchronized"],
        data,
        "NTP or equivalent synchronization",
        "Kiểm tra đồng bộ giờ bằng Chrony/NTP hoặc tương đương",
    )
