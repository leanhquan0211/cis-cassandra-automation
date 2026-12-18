"""CIS 2.1. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide, review


# Đọc cơ chế xác thực được khai báo trong cấu hình Cassandra.
def collect(ctx):
    return {"authenticator": ctx.config().get("authenticator", "AllowAllAuthenticator")}


# Phát hiện tắt xác thực hoặc chuyển cơ chế tùy biến sang rà soát.
def evaluate(data, policy):
    value = str(data["authenticator"]).split(".")[-1]
    if value == "AllowAllAuthenticator":
        return decide(
            False, data, "PasswordAuthenticator", "Xác thực đang bị vô hiệu hóa"
        )
    if value != "PasswordAuthenticator":
        return review(
            data,
            "Enabled authentication",
            "Cần xác nhận authenticator tùy biến có thực hiện xác thực",
        )
    return decide(
        True,
        data,
        "PasswordAuthenticator",
        "Đã cấu hình cơ chế xác thực được hướng dẫn bởi CIS",
    )
