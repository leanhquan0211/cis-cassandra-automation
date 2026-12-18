"""CIS 2.2. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide, review


# Đọc cơ chế phân quyền được khai báo trong cấu hình Cassandra.
def collect(ctx):
    return {"authorizer": ctx.config().get("authorizer", "AllowAllAuthorizer")}


# Phát hiện tắt phân quyền hoặc chuyển cơ chế tùy biến sang rà soát.
def evaluate(data, policy):
    value = str(data["authorizer"]).split(".")[-1]
    if value == "AllowAllAuthorizer":
        return decide(
            False, data, "CassandraAuthorizer", "Phân quyền đang bị vô hiệu hóa"
        )
    if value != "CassandraAuthorizer":
        return review(
            data,
            "Enabled authorization",
            "Cần xác nhận authorizer tùy biến có kiểm soát quyền",
        )
    return decide(
        True,
        data,
        "CassandraAuthorizer",
        "Đã cấu hình cơ chế phân quyền được hướng dẫn bởi CIS",
    )
