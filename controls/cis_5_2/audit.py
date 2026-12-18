"""CIS 5.2. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide


# Đọc enabled và optional của client_encryption_options.
def collect(ctx):
    config = ctx.config().get("client_encryption_options", {})
    return {
        "enabled": config.get("enabled", False),
        "optional": config.get("optional", False),
    }


# Theo Audit CIS, enabled=true đạt dù optional còn true.
def evaluate(data, policy):
    if type(data.get("enabled")) is not bool or type(data.get("optional")) is not bool:
        raise ValueError("Invalid client encryption flags")
    return decide(
        data["enabled"],
        data,
        {"enabled": True, "optional": "true or false accepted by the Audit procedure"},
        "Đánh giá theo Audit CIS: enabled=true đạt kể cả optional=true. Remediation hướng tới optional=false",
    )
