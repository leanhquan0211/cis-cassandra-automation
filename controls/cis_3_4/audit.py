"""CIS 3.4. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide, review


# Đọc tài khoản riêng cùng đặc quyền tiến trình Cassandra.
def collect(ctx):
    return {"account": ctx.fact("account"), "privileges": ctx.privileges()}


# Kiểm tra tài khoản riêng và đặc quyền OS theo phép kiểm tra 1.5.
def evaluate(data, policy):
    from controls.cis_1_5.audit import evaluate as service_check

    service = service_check(data["privileges"], policy)
    if service.status != "PASS":
        return service
    account = data["account"]
    process = data["privileges"]["service"]
    expected = policy.get("platform", {})
    if not expected.get("dedicated_user") or not expected.get("dedicated_group"):
        return review(
            data,
            "Dedicated non-privileged service account",
            "Cần xác nhận danh tính dành riêng cho dịch vụ",
        )
    good = (
        account["exists"] is True
        and account["user"] == expected["dedicated_user"]
        and account["group"] == expected["dedicated_group"]
        and process["uid"] == account["uid"]
        and process["unit_user"] == account["user"]
        and process["unit_group"] == account["group"]
    )
    return decide(
        good,
        data,
        "Dedicated service identity without administrative rights",
        "Đối chiếu tài khoản riêng, tiến trình thật và đặc quyền hệ điều hành",
    )
