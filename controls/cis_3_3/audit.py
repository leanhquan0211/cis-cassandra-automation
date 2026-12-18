"""CIS 3.3. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide, review
from cis_lab.control_utils import approved_roles, roles, closures, resource_contains


# Thu thập đầy đủ role, membership và các quyền CQL trực tiếp.
def collect(ctx):
    return ctx.shared("roles")


# Tìm role và quyền thừa, gồm cả quyền nhận qua kế thừa.
def evaluate(data, policy):
    observed = roles(data)
    approved_inventory = approved_roles(policy)
    if approved_inventory is None:
        return review(
            {"roles": list(observed)},
            "Necessary roles and permissions",
            "Cần người có trách nhiệm xác định role/quyền cần thiết",
        )
    ancestry = closures(observed)
    expected_ancestry = closures(approved_inventory)
    permissions = data["permissions"]
    if not isinstance(permissions, list):
        raise ValueError("Incomplete permission inventory")
    violations = []
    for name, current in observed.items():
        if name not in approved_inventory:
            violations.append({"kind": "unapproved_role", "role": name})
            continue
        expected = approved_inventory[name]
        if current["is_superuser"] and expected.get("is_superuser") is not True:
            violations.append({"kind": "unapproved_superuser", "role": name})
        if current["can_login"] and expected.get("can_login") is not True:
            violations.append({"kind": "unapproved_login", "role": name})
        if set(current["member_of"]) - set(expected.get("member_of", [])):
            violations.append({"kind": "excess_membership", "role": name})
        if current["is_superuser"] and expected.get("is_superuser") is True:
            continue
        # Quyền được duyệt cũng gồm các quyền nhận từ role tổ tiên.
        allowed = []
        for parent in expected_ancestry[name]:
            for approved_grant in approved_inventory[parent].get("permissions", []):
                allowed.append(approved_grant)

        effective = []
        for observed_grant in permissions:
            if observed_grant["role"] in ancestry[name]:
                effective.append(observed_grant)
        for grant in effective:
            permission_approved = False
            for approved_grant in allowed:
                same_permission = approved_grant["permission"] == grant["permission"]
                if not same_permission:
                    continue
                resource_approved = resource_contains(
                    approved_grant["resource"], grant["resource"]
                )
                if resource_approved:
                    permission_approved = True
                    break
            if not permission_approved:
                violations.append(
                    {"kind": "excess_permission", "role": name, "grant": grant}
                )
    return decide(
        not violations,
        {"violations": violations, "role_count": len(observed)},
        "No unnecessary roles or excessive privileges",
        "Đối chiếu nhu cầu đã duyệt, gồm quyền được kế thừa",
    )
