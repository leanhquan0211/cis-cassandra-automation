"""TV2 evaluators. All live I/O is supplied by the shared SSH collector."""
import time
import uuid
from checks.access.common import result
from checks.access.policy import role_closures

CONTROLS = ("2.1", "2.2", "3.1", "3.2")


def _observation(facts, kind):
    item = (facts or {}).get("assessment", {}).get(kind)
    if not isinstance(item, dict) or item.get("error"):
        raise ValueError("Missing or failed observation")
    return item


def _setting(control, facts, policy):
    observation = _observation(facts, "settings")
    config = observation["config"]
    key, secure, default = {"2.1": ("authenticator", "PasswordAuthenticator", "AllowAllAuthenticator"),
                            "2.2": ("authorizer", "CassandraAuthorizer", "AllowAllAuthorizer")}[control]
    actual = str(config.get(key, default)).split(".")[-1]
    expected = policy.get("auth", {}).get(key)
    if observation.get("service_active") is not True:
        raise ValueError("Service is not active")
    if observation.get("config_loaded") is not True:
        return "NEEDS_REVIEW", actual, expected, "Cannot establish configuration loaded by the running process"
    if actual == default:
        return "FAIL", actual, secure, "Running configuration permits unrestricted access"
    if expected != secure:
        return "NEEDS_REVIEW", actual, secure, "Explicit secure authentication/authorization policy is required"
    return ("PASS" if actual == secure else "NEEDS_REVIEW"), actual, secure, "Running setting compared with policy"


def _separate_admin(facts, policy):
    observation = _observation(facts, "roles")
    roles, closures = role_closures(observation)
    expected = policy.get("auth", {}).get("approved_superusers")
    actual = {"effective_superusers": sorted(name for name, inherited in closures.items()
              if any(roles[parent]["is_superuser"] for parent in inherited))}
    if not isinstance(expected, list) or not expected or any(not isinstance(n, str) or not n for n in expected):
        return "NEEDS_REVIEW", actual, None, "Approved replacement administrators are missing"
    if "cassandra" in actual["effective_superusers"]:
        return "FAIL", actual, expected, "Vendor default role still has effective superuser privileges"
    unauthorized = sorted(set(actual["effective_superusers"]) - set(expected))
    if unauthorized:
        return "FAIL", {**actual, "unauthorized": unauthorized}, expected, "Unapproved effective superuser roles exist"
    ready = any(name != "cassandra" and name in roles and roles[name]["can_login"] and
                name in actual["effective_superusers"] for name in expected)
    return ("PASS" if ready else "FAIL"), actual, expected, "Default role separated from a policy-approved login administrator"


def _default_password(facts, policy):
    observation = _observation(facts, "default_password")
    actual = observation.get("default_login")
    if observation.get("known_login_succeeded") is not True or actual not in ("ACCEPTED", "AUTH_FAILED"):
        raise ValueError("Default credential test was inconclusive")
    return ("FAIL" if actual == "ACCEPTED" else "PASS"), {"vendor_default_login": actual}, \
        "Vendor default credential is rejected", "Default login checked against a reachable authenticated endpoint"


def _check(control, target, policy, *, facts=None, run_id=None, policy_ref="policies/lab.yml", **kwargs):
    start = time.perf_counter()
    try:
        if control in ("2.1", "2.2"):
            verdict = _setting(control, facts, policy)
        elif control == "3.1":
            verdict = _separate_admin(facts, policy)
        else:
            verdict = _default_password(facts, policy)
        status, actual, expected, reason = verdict
    except (KeyError, TypeError, ValueError):
        status, actual, expected, reason = "ERROR", None, None, "Required authenticated node evidence is missing or invalid"
    return result(control, target, status, actual, expected, reason,
                  run_id=run_id or "run-" + uuid.uuid4().hex, policy_ref=policy_ref,
                  evidence="Shared collector: settings/role/default-login observations; no secrets included",
                  duration_ms=(time.perf_counter() - start) * 1000)


def check_2_1_authentication_enabled(target_node, policy, **kwargs):
    return _check("2.1", target_node, policy, **kwargs)


def check_2_2_authorization_enabled(target_node, policy, **kwargs):
    return _check("2.2", target_node, policy, **kwargs)


def check_3_1_separate_admin(target_node, policy, **kwargs):
    return _check("3.1", target_node, policy, **kwargs)


def check_3_2_default_password_changed(target_node, policy, **kwargs):
    return _check("3.2", target_node, policy, **kwargs)


def run_all_checks(target_node, policy, *, facts=None, run_id=None, policy_ref="policies/lab.yml"):
    run_id = run_id or "run-" + uuid.uuid4().hex
    return [_check(control, target_node, policy, facts=facts, run_id=run_id, policy_ref=policy_ref)
            for control in CONTROLS]
