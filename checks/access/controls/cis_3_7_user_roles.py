from ..policy import approved_roles_by_name, policy_problem, role_closures


def evaluate_role_memberships(observation, policy, now=None):
    roles, closures = role_closures(observation)
    actual = {
        "user_defined_roles": [
            {
                "role": name,
                "can_login": role["can_login"],
                "member_of": sorted(role["member_of"]),
                "effective_memberships": sorted(closures[name] - {name}),
            }
            for name, role in sorted(roles.items())
            if name != "cassandra"
        ]
    }
    problem = policy_problem(policy, now)
    approved = approved_roles_by_name(policy) if not problem else None
    if approved is None:
        return "NEEDS_REVIEW", actual, None, problem or "Approved role membership policy is missing or invalid"
    expected_roles = sorted(set(approved) - {"cassandra"})
    approved_closures = role_closures({"complete": True, "roles": list(approved.values())})[1]
    expected = {"user_defined_roles": [
        {"role": name, "can_login": approved[name]["can_login"], "member_of": sorted(approved[name]["member_of"]),
         "effective_memberships": sorted(approved_closures[name] - {name})}
        for name in expected_roles
    ]}
    violations = []
    for name in sorted((set(roles) | set(approved)) - {"cassandra"}):
        if name not in roles or name not in approved:
            violations.append({"role": name, "kind": "missing_role" if name not in roles else "unapproved_role"})
            continue
        fields = {
            "can_login": (roles[name]["can_login"], approved[name]["can_login"]),
            "member_of": (sorted(roles[name]["member_of"]), sorted(approved[name]["member_of"])),
            "effective_memberships": (sorted(closures[name] - {name}), sorted(approved_closures[name] - {name})),
        }
        for field, (current, wanted) in fields.items():
            if current != wanted:
                violations.append({"role": name, "kind": field, "actual": current, "expected": wanted})
    actual["violations"] = violations
    if violations:
        return "FAIL", actual, expected, "Role login or membership differs from policy"
    return "PASS", actual, expected, "User-defined role login and memberships match policy"
