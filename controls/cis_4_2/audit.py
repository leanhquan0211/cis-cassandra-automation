"""CIS 4.2. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide


# Đọc cờ enabled của audit_logging_options.
def collect(ctx):
    options = ctx.config().get("audit_logging_options", {})
    return {
        "enabled": options.get("enabled", False),
        # Dùng cả tùy chọn audit để phát hiện thay đổi ngữ cảnh đã được rà soát.
        "audit_options": options,
    }


# Đạt kỹ thuật khi cờ audit enabled đúng bằng true.
def evaluate(data, policy):
    return decide(
        data.get("enabled") is True,
        data,
        {"enabled": True},
        "CIS 4.2 yêu cầu audit_logging_options.enabled=true, mọi giá trị khác không đạt theo phần Audit",
    )
