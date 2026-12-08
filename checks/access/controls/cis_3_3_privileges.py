from ..common import IncompleteObservation
from ..policy import approved_roles_by_name, policy_problem, role_closures


def evaluate_privileges(observation, policy, now=None):
    roles, closures = role_closures(observation)
    permissions = _permissions(observation, roles)
    problem = policy_problem(policy, now)
    approved = approved_roles_by_name(policy) if not problem else None
    if problem or approved is None or policy["access"].get("closed_world_permissions") is not True:
        reason = problem or "A complete closed-world role/permission policy is required"
        return "NEEDS_REVIEW", {"observed_role_count": len(roles)}, None, reason
    auth = policy.get("auth")
    superusers = auth.get("approved_superusers") if isinstance(auth, dict) else None
    if not isinstance(superusers, list) or not superusers:
        return "NEEDS_REVIEW", None, None, "Approved superuser policy is missing"
    policy_closures = role_closures({"complete": True, "roles": list(approved.values())})[1]
    violations = []
    for name in sorted(set(roles) | set(approved)):
        if name not in approved:
            violations.append({"kind": "unapproved_role", "role": name})
            continue
        if name not in roles:
            violations.append({"kind": "missing_role", "role": name})
            continue
        current_role = roles[name]
        approved_role = approved[name]
        for flag in ("is_superuser", "can_login"):
            if current_role[flag] != approved_role[flag]:
                violations.append({
                    "kind": "role_property",
                    "role": name,
                    "property": flag,
                    "actual": current_role[flag],
                    "expected": approved_role[flag],
                })
        if set(current_role["member_of"]) != set(approved_role["member_of"]):
            violations.append({
                "kind": "membership",
                "role": name,
                "actual": sorted(current_role["member_of"]),
                "expected": sorted(approved_role["member_of"]),
            })
        if any(roles[parent]["is_superuser"] for parent in closures[name]) and name not in superusers:
            violations.append({"kind": "effective_superuser", "role": name})
        if name in superusers:
            continue

        approved_grants = [
            grant
            for parent in policy_closures[name]
            for grant in approved[parent]["permissions"]
        ]
        effective_grants = [grant for grant in permissions if grant["role"] in closures[name]]

        for required in approved_grants:
            if not any(
                grant["permission"] == required["permission"]
                and resource_contains(grant["resource"], required["resource"])
                for grant in effective_grants
            ):
                violations.append({
                    "kind": "missing_permission",
                    "role": name,
                    "permission": required["permission"],
                    "resource": required["resource"],
                })

        for grant in effective_grants:
            if not any(
                allowed["permission"] == grant["permission"]
                and resource_contains(allowed["resource"], grant["resource"])
                for allowed in approved_grants
            ):
                violations.append({
                    "kind": "excess_permission",
                    "role": name,
                    "granted_to": grant["role"],
                    "permission": grant["permission"],
                    "resource": grant["resource"],
                })

    actual = {"violations": violations, "observed_role_count": len(roles)}
    expected = {"approved_roles": sorted(approved), "closed_world_permissions": True}
    if violations:
        return "FAIL", actual, expected, "Role or effective permission deviates from policy"
    return "PASS", actual, expected, "Roles and effective permissions are within policy"


def resource_contains(approved, observed):
    """Approved parent resources cover descendants, never the reverse."""
    if not isinstance(approved, str) or not isinstance(observed, str):
        return False
    if approved == observed:
        return True
    approved_parts = approved.split("/")
    observed_parts = observed.split("/")
    if approved_parts == ["data", "all"]:
        return observed_parts[0] == "data" and len(observed_parts) >= 2
    if len(approved_parts) == 3 and approved_parts[:2] == ["data", "keyspace"]:
        return (
            len(observed_parts) == 4
            and observed_parts[:2] == ["data", "table"]
            and approved_parts[2] == observed_parts[2]
        )
    if approved_parts == ["roles", "all"]:
        return len(observed_parts) == 2 and observed_parts[0] == "roles"
    return False


def _permissions(observation, by_name):
    permissions = observation.get("permissions")
    if not isinstance(permissions, list):
        raise IncompleteObservation("Permission inventory is missing")
    for item in permissions:
        if not isinstance(item, dict) or item.get("role") not in by_name:
            raise IncompleteObservation("Permission refers to an unknown role")
        if not isinstance(item.get("permission"), str) or not isinstance(item.get("resource"), str):
            raise IncompleteObservation("Malformed permission record")
    return permissions
