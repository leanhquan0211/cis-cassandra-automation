"""CIS 3.1. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide, review
from cis_lab.control_utils import approved, roles


# Lấy danh sách role và quyền đăng nhập qua CQL đã xác thực.
def collect(ctx):
    return ctx.shared("roles")


# Kiểm tra quản trị thay thế và superuser ngoài danh sách duyệt.
def evaluate(data, policy):
    by_name = roles(data)
    actual = []
    for role_name, role in by_name.items():
        if role["is_superuser"]:
            actual.append(role_name)
    actual.sort()
    if "cassandra" in actual:
        return decide(
            False,
            {"superusers": actual},
            "Default cassandra role is not superuser",
            "Role mặc định vẫn giữ superuser",
        )
    expected = policy.get("auth", {}).get("approved_superusers")
    if not approved(policy) or not isinstance(expected, list) or not expected:
        return review(
            {"superusers": actual},
            "Approved replacement administrators",
            "Chưa có căn cứ danh sách quản trị được chấp thuận",
        )
    unapproved = sorted(set(actual) - set(expected))
    replacement = False
    for role_name in actual:
        if role_name in expected and by_name[role_name]["can_login"]:
            replacement = True
            break
    return decide(
        not unapproved and replacement,
        {"superusers": actual, "unapproved": unapproved},
        expected,
        "Tách quản trị mặc định và đối chiếu superuser trực tiếp theo CIS",
    )
