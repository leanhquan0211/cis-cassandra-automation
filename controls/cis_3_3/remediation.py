"""Remove unnecessary roles, explicit grants, memberships and privileges."""

from cis_lab.remediation_support import administrator


from cis_lab.remediation_support import administrator


from copy import deepcopy
from .audit import evaluate
from cis_lab.control_utils import role_state_sha256
from cis_lab.remediation_support import (
    cql_inventory,
    protect_role,
    cql_resource,
    require,
    identifier,
)

CAPABILITY = {
    "supported": True,
    "reason": "Reviewed role/permission cleanup, preserving owner/member access",
    "signed_approval_required": True,
}


# Mô phỏng thu hồi quyền thừa trước khi đưa thao tác CQL vào plan.
def plan(observation, policy, inputs=None):
    observed, expected = cql_inventory(observation, policy)
    after = deepcopy(observation)
    operations = []
    unnecessary = sorted(set(observed) - set(expected))
    for name in unnecessary:
        require(
            name != "cassandra",
            "Review the vendor role through 3.1/3.2 before general cleanup",
        )
        protect_role(name, observed)
    for name, current in sorted(observed.items()):
        if name in unnecessary:
            continue
        desired = expected[name]
        flags = []
        if current["is_superuser"] and not desired["is_superuser"]:
            flags.append(("superuser", "is_superuser"))
        if current["can_login"] and not desired["can_login"]:
            flags.append(("login", "can_login"))
        extra = set(current["member_of"]) - set(desired.get("member_of", []))
        if flags or extra:
            protect_role(name, observed)
        record = next(r for r in after["roles"] if r["role"] == name)
        for operation, field in flags:
            operations.append({"operation": operation, "role": name, "value": False})
            record[field] = False
        for parent in sorted(extra):
            identifier(parent)
            operations.append(
                {"operation": "membership", "role": name, "parent": parent}
            )
            record["member_of"].remove(parent)
    # Revoke every explicit grant responsible for an excessive effective grant.
    excess = evaluate(after, policy)
    grants = set()
    for v in (excess.actual or {}).get("violations", []):
        if v["kind"] == "excess_permission" and v["grant"]["role"] not in unnecessary:
            grants.add(tuple(sorted(v["grant"].items())))
    for frozen in sorted(grants):
        grant = dict(frozen)
        protect_role(grant["role"], observed)
        cql_resource(grant["resource"])
        require(
            grant["permission"]
            in {
                "CREATE",
                "ALTER",
                "DROP",
                "SELECT",
                "MODIFY",
                "AUTHORIZE",
                "DESCRIBE",
                "EXECUTE",
            },
            "Unsupported permission name",
        )
        operations.append({"operation": "permission", **grant})
        after["permissions"] = [g for g in after["permissions"] if g != grant]
    # Dependencies of a removed role are revoked before dropping the role itself.
    for name in unnecessary:
        for child in after["roles"]:
            if name in child["member_of"]:
                protect_role(child["role"], observed)
                operations.append(
                    {"operation": "membership", "role": child["role"], "parent": name}
                )
                child["member_of"].remove(name)
        operations.append({"operation": "drop", "role": name})
        after["roles"] = [r for r in after["roles"] if r["role"] != name]
        after["permissions"] = [g for g in after["permissions"] if g["role"] != name]
    require(operations, "No unnecessary role or excess permission to remove")
    require(
        evaluate(after, policy).status == "PASS",
        "Proposed cleanup does not resolve the finding; review policy",
    )
    result = {
        "operations": operations,
        "before_sha256": role_state_sha256(observation),
        "after_sha256": role_state_sha256(after),
    }
    if len(operations) == 1 and operations[0]["operation"] == "permission":
        result["grant"] = {
            k: operations[0][k] for k in ("role", "resource", "permission")
        }
    return administrator(result, inputs or {}, policy)


# Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi.
def prepare(ctx, parameters, inputs=None):
    return [{"type": "cql", **parameters}]
