"""CIS 3.8. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide, review
from cis_lab.control_utils import approved, roles


# Lấy thuộc tính superuser trực tiếp của các role trên cụm.
def collect(ctx):
    return ctx.shared("roles")


# Đối chiếu các superuser trực tiếp với nhu cầu đã duyệt.
def evaluate(data, policy):
    observed = roles(data)
    actual = []
    for role_name, role in observed.items():
        if role["is_superuser"]:
            actual.append(role_name)
    actual.sort()
    expected = policy.get("auth", {}).get("approved_superusers")
    if not approved(policy) or not isinstance(expected, list):
        return review(
            {"superusers": actual},
            "Necessary approved superusers",
            "Cần quyết định sự cần thiết của từng superuser",
        )
    unauthorized = sorted(set(actual) - set(expected))
    return decide(
        not unauthorized,
        {"superusers": actual, "unauthorized": unauthorized},
        expected,
        "Rà soát superuser trực tiếp theo truy vấn CIS, không yêu cầu mọi tài khoản được duyệt phải tồn tại",
    )
