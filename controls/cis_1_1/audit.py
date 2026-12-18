"""CIS 1.1. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide, review


# Đọc user, group và quan hệ thành viên của tài khoản dịch vụ.
def collect(ctx):
    import os

    data = dict(ctx.fact("account"))
    if data.get("exists"):
        data["member"] = data["group_gid"] in os.getgrouplist(data["user"], data["gid"])
    return data


# Đối chiếu user/group dành riêng và quan hệ thành viên.
def evaluate(data, policy):
    # CIS requires an existing dedicated user/group and group membership.
    if data["exists"] is not True:
        return decide(
            False, data, "Dedicated user and group", "Không có user/group dịch vụ"
        )
    expected = policy.get("platform", {})
    user, group = expected.get("dedicated_user"), expected.get("dedicated_group")
    if not user or not group:
        return review(
            data,
            "Dedicated service identity",
            "Cần xác định tài khoản/group dành riêng cho Cassandra",
        )
    return decide(
        data["user"] == user
        and data["group"] == group
        and data.get("member", data["gid"] == data["group_gid"]),
        data,
        {"user": user, "group": group},
        "Đối chiếu user/group dịch vụ và quan hệ thành viên",
    )
