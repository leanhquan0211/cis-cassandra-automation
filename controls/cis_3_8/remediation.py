"""CIS 3.8 remediation. Explicit environment inputs, signed plan, then post-audit."""

from cis_lab.remediation_support import administrator


from cis_lab.remediation_support import administrator

CAPABILITY = {
    "supported": True,
    "reason": "Backend implemented for the documented Ubuntu 22.04 / Cassandra 4.0 lab scope",
    "signed_approval_required": True,
}

from cis_lab.remediation_support import roles, approved, protect_role, require


# Chọn superuser thừa và bảo đảm vẫn còn quản trị hợp lệ.
def plan(data, policy, inputs=None):
    observed = roles(data)
    expected = policy.get("auth", {}).get("approved_superusers")
    require(
        approved(policy) and isinstance(expected, list),
        "Review necessary superusers first",
    )
    require(
        any(
            n in expected and r["is_superuser"] and r["can_login"]
            for n, r in observed.items()
        ),
        "Keep a verified approved login administrator",
    )
    targets = sorted(
        n for n, r in observed.items() if r["is_superuser"] and n not in expected
    )
    for n in targets:
        protect_role(n, observed)
    require(targets, "No excess superuser found")
    return administrator(
        {
            "operations": [
                {"operation": "superuser", "role": n, "value": False} for n in targets
            ]
        },
        inputs or {},
        policy,
    )


# Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi.
def prepare(ctx, parameters, inputs=None):
    return [{"type": "cql", **parameters}]
