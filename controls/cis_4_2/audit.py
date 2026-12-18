"""CIS 4.2. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide


# Đọc cờ enabled của audit_logging_options.
def collect(ctx):
    return {
        "enabled": ctx.config().get("audit_logging_options", {}).get("enabled", False)
    }


# Đạt kỹ thuật khi cờ audit enabled đúng bằng true.
def evaluate(data, policy):
    return decide(
        data.get("enabled") is True,
        data,
        {"enabled": True},
        "CIS 4.2 yêu cầu audit_logging_options.enabled=true, mọi giá trị khác không đạt theo phần Audit",
    )
