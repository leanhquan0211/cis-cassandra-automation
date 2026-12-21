"""CIS 3.6. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide, review


# Đọc network_authorizer và tiền điều kiện authenticator.
def collect(ctx):
    c = ctx.config()
    data = {
        "network_authorizer": c.get("network_authorizer", "AllowAllNetworkAuthorizer"),
        "authenticator": c.get("authenticator", "AllowAllAuthenticator"),
    }
    if (
        str(data["network_authorizer"]).split(".")[-1] == "CassandraNetworkAuthorizer"
        and str(data["authenticator"]).split(".")[-1] == "PasswordAuthenticator"
    ):
        try:
            data["review_roles"] = ctx.shared("roles")
            data["dc_permissions"] = ctx.shared("dc_permissions")
        except Exception as error:
            # Không thêm điều kiện PASS/FAIL của CIS, chỉ chặn kế thừa khi thiếu ngữ cảnh.
            data["review_context_error"] = type(error).__name__
    return data


# Kiểm tra phân quyền DC và xác thực theo cơ chế CIS hướng dẫn.
def evaluate(data, policy):
    network = str(data["network_authorizer"]).split(".")[-1]
    auth = str(data["authenticator"]).split(".")[-1]
    if network == "AllowAllNetworkAuthorizer" or auth == "AllowAllAuthenticator":
        return decide(
            False,
            data,
            "CassandraNetworkAuthorizer and PasswordAuthenticator",
            "Cơ chế phân quyền DC hoặc tiền điều kiện xác thực chưa bật",
        )
    if network != "CassandraNetworkAuthorizer" or auth != "PasswordAuthenticator":
        return review(
            data,
            "Enabled datacenter authorization",
            "Cần xác nhận cơ chế phân quyền/xác thực tùy biến",
        )
    return decide(
        True,
        data,
        {
            "network_authorizer": "CassandraNetworkAuthorizer",
            "authenticator": "PasswordAuthenticator",
        },
        "Cấu hình theo CIS, không yêu cầu hai DC hoặc probe bổ sung để kết luận",
    )
