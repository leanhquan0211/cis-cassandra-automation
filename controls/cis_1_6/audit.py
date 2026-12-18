"""CIS 1.6. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide


# Đọc trạng thái đồng bộ giờ từ Chrony hoặc timedatectl.
def collect(ctx):
    return ctx.fact("clock")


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
