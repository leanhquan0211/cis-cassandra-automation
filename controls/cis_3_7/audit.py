"""CIS 3.7. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide, review
from cis_lab.control_utils import approved_roles, roles


# Lấy LOGIN và membership từ danh sách role đã xác minh.
def collect(ctx):
    return ctx.shared("roles")


# Tìm LOGIN và membership không còn nhu cầu được duyệt.
def evaluate(data, policy):
    observed = roles(data)
    expected = approved_roles(policy)
    actual = [
        {k: r[k] for k in ("role", "can_login", "member_of")}
        for n, r in observed.items()
        if n != "cassandra"
    ]
    if expected is None:
        return review(
            actual,
            "Necessary role logins and memberships",
            "Cần rà soát nhu cầu đăng nhập và cấp role",
        )
    violations = []
    for name, r in observed.items():
        if name == "cassandra":
            continue
        if (
            name not in expected
            or (r["can_login"] and not expected[name]["can_login"])
            or set(r["member_of"]) - set(expected[name].get("member_of", []))
        ):
            violations.append(name)
    return decide(
        not violations,
        {"roles": actual, "violations": violations},
        "Approved login and memberships",
        "Đối chiếu các quan hệ đang tồn tại, không coi thiếu role mong đợi là quyền thừa",
    )
