from ..policy import policy_problem, role_closures


def evaluate_superusers(observation, policy, now=None):
    roles, closures = role_closures(observation)
    effective_superusers = sorted(
        name for name, inherited in closures.items()
        if any(roles[parent]["is_superuser"] for parent in inherited)
    )
    problem = policy_problem(policy, now)
    auth = policy.get("auth") if isinstance(policy, dict) else None
    approved = auth.get("approved_superusers") if isinstance(auth, dict) else None
    if problem or not isinstance(approved, list) or not approved or any(not isinstance(n, str) for n in approved):
        reason = problem or "Approved superuser policy is missing or malformed"
        return "NEEDS_REVIEW", {"effective_superusers": effective_superusers}, None, reason

    unauthorized = sorted(set(effective_superusers) - set(approved))
    missing = sorted(set(approved) - set(effective_superusers))
    actual = {"effective_superusers": effective_superusers, "unauthorized": unauthorized, "missing": missing}
    expected = {"approved_superusers": sorted(approved)}
    if unauthorized or missing:
        return "FAIL", actual, expected, "Unexpected or missing effective superusers"
    return "PASS", actual, expected, "Effective superusers match approved policy"
