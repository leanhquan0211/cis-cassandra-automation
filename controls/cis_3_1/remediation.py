"""CIS 3.1 remediation. Explicit environment inputs, signed plan, then post-audit."""

CAPABILITY = {
    "supported": True,
    "reason": "Backend implemented for the documented Ubuntu 22.04 / Cassandra 4.0 lab scope",
    "signed_approval_required": True,
}

from cis_lab.remediation_support import (
    approved,
    roles,
    identifier,
    require,
    protect_role,
    secret_ref,
)


# Chuẩn bị quản trị thay thế trước khi bỏ superuser không được duyệt.
def plan(data, policy, inputs=None):
    inputs = inputs or {}
    observed = roles(data)
    approved_admins = policy.get("auth", {}).get("approved_superusers", [])
    require(
        approved(policy) and approved_admins, "Review replacement administrators first"
    )
    admin = identifier(inputs.get("replacement_admin"))
    require(
        admin != "cassandra" and admin in approved_admins,
        "Replacement must be an approved non-default administrator",
    )
    password = secret_ref(inputs, "password_secret")
    unauthorized = sorted(
        n for n, r in observed.items() if r["is_superuser"] and n not in approved_admins
    )
    for name in unauthorized:
        if name != "cassandra":
            protect_role(name, observed)
    operations = [
        {"operation": "ensure_admin", "role": admin, "password_secret": password}
    ]
    for role_name in unauthorized:
        operations.append({"operation": "superuser", "role": role_name, "value": False})
    return {"operations": operations}


# Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi.
def prepare(ctx, parameters, inputs=None):
    return [{"type": "cql", **parameters}]
