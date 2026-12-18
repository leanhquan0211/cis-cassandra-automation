"""CIS 5.1. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide


# Đọc chế độ mã hóa liên node trong server_encryption_options.
def collect(ctx):
    configuration = ctx.config()
    server_tls = configuration.get("server_encryption_options", {})
    encryption_mode = server_tls.get("internode_encryption", "none")
    return {"internode_encryption": encryption_mode}


# Chấp nhận all/dc/rack theo phần Audit CIS, từ chối none.
def evaluate(data, policy):
    mode = data["internode_encryption"]
    if not isinstance(mode, str):
        raise ValueError("Invalid internode encryption mode")
    return decide(
        mode in {"all", "dc", "rack"},
        data,
        {"internode_encryption": ["all", "dc", "rack"]},
        "Phần Audit CIS chấp nhận all/dc/rack, none không đạt",
    )
