"""CIS 3.7 remediation. Explicit environment inputs, signed plan, then post-audit."""

from cis_lab.remediation_support import administrator


from cis_lab.remediation_support import administrator

CAPABILITY = {
    "supported": True,
    "reason": "Backend implemented for the documented Ubuntu 22.04 / Cassandra 4.0 lab scope",
    "signed_approval_required": True,
}

from cis_lab.remediation_support import cql_inventory, protect_role, require


# Chọn membership và LOGIN thừa, giữ nguyên role thành viên.
def plan(data, policy, inputs=None):
    observed, expected = cql_inventory(data, policy)
    operations = []
    for name, role in sorted(observed.items()):
        if name == "cassandra":
            continue
        require(
            name in expected, "Resolve unapproved roles with 3.3 or review policy first"
        )
        extra = sorted(
            set(role["member_of"]) - set(expected[name].get("member_of", []))
        )
        if extra or (role["can_login"] and not expected[name]["can_login"]):
            protect_role(name, observed)
        for parent in extra:
            operations.append(
                {"operation": "membership", "role": name, "parent": parent}
            )
        if role["can_login"] and not expected[name]["can_login"]:
            operations.append({"operation": "login", "role": name, "value": False})
    require(operations, "No unnecessary LOGIN/membership to revoke")
    return administrator({"operations": operations}, inputs or {}, policy)


# Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi.
def prepare(ctx, parameters, inputs=None):
    return [{"type": "cql", **parameters}]
