"""TV4 checks from shared observations; configuration alone never proves live TLS."""
import time
import uuid
from checks.access.common import result

DEFAULT_OWNER = "TV4"
CONTROLS = ("4.1", "4.2", "5.1", "5.2")


def observation(facts, key):
    value = (facts or {}).get("assessment", {}).get(key)
    if not isinstance(value, dict) or value.get("error"):
        raise ValueError("Missing or failed observation")
    return value


def protocol_problem(actual, tls_policy):
    minimum = tls_policy.get("min_tls_version")
    allowed = {"TLSv1.2": {"TLSv1.2", "TLSv1.3"}, "TLSv1.3": {"TLSv1.3"}}.get(minimum)
    if allowed is None:
        return "NEEDS_REVIEW", "An explicit supported minimum TLS version is required"
    protocols = actual.get("accepted_protocols")
    protocol = actual.get("protocol")
    if protocols is None and protocol not in (None, "TLS"):
        protocols = [protocol]
    if protocols is None:
        return "NEEDS_REVIEW", "Explicit server protocol restrictions are needed; a successful TLS 1.2 handshake alone cannot exclude older protocols"
    if not isinstance(protocols, list) or not protocols or any(not isinstance(p, str) for p in protocols):
        raise ValueError("Invalid accepted TLS protocols")
    # Cassandra 4.0.19 EncryptionOptions.acceptedProtocols appends an explicit
    # non-generic `protocol` even when accepted_protocols is already configured.
    if protocol not in (None, "TLS"):
        protocols = [*protocols, protocol]
    if not set(protocols) <= allowed:
        return "FAIL", "Server accepts protocols below the minimum TLS policy"
    return None


def evaluate(control, facts, policy):
    settings = observation(facts, "settings")
    if settings.get("service_active") is not True:
        raise ValueError("Service is not active")
    config = settings["config"]
    options = policy.get("observability_tls", {})
    if settings.get("config_loaded") is not True:
        return "NEEDS_REVIEW", None, None, "Cannot establish configuration loaded by the live process"
    if control == "4.1":
        log = observation(facts, "logging")
        levels = log.get("levels", {})
        root = levels.get("ROOT")
        expected = options.get("logging", {}).get("valid_levels")
        if root is None:
            raise ValueError("Missing root logging level")
        actual = {"runtime_root": root, "configured_root": log.get("configured_root"), "levels": levels}
        if "OFF" in levels.values() or str(log.get("configured_root", "")).upper() == "OFF":
            return "FAIL", actual, expected, "At least one observed logger is disabled"
        if not isinstance(expected, list) or not expected:
            return "NEEDS_REVIEW", actual, None, "Allowed logging levels are missing from policy"
        persistent = str(log.get("configured_root", "")).upper()
        if persistent.startswith("${") or persistent not in expected:
            return "NEEDS_REVIEW", actual, expected, "Persistent root level needs review"
        return ("PASS" if root in expected else "FAIL"), actual, expected, "Live and persistent logging levels checked"
    if control == "4.2":
        actual = config.get("audit_logging_options", {})
        expected = options.get("audit", {})
        logger = actual.get("logger", {})
        logger = logger.get("class_name") if isinstance(logger, dict) else logger
        if actual.get("enabled") is not True:
            return "FAIL", actual, expected, "Audit logging is disabled"
        if not expected or expected.get("enabled") is not True:
            return "NEEDS_REVIEW", actual, None, "Audit policy is missing"
        if str(logger).split(".")[-1] != expected.get("logger", "BinAuditLogger"):
            return "FAIL", actual, expected, "Audit logger differs from policy"
        for key, value in expected.items():
            if key in ("enabled", "logger"):
                continue
            defaults = {"roll_cycle": "HOURLY", "block": True, "max_queue_weight": 268435456,
                        "max_log_size": 17179869184, "included_keyspaces": "",
                        "excluded_keyspaces": "system,system_schema,system_virtual_schema"}
            observed = actual.get(key, defaults.get(key))
            if key.startswith(("included_", "excluded_")):
                observed = {item.strip() for item in str(observed or "").split(",") if item.strip()}
                value = {item.strip() for item in str(value or "").split(",") if item.strip()}
            if observed != value:
                return "FAIL", actual, expected, "Audit options differ from policy: " + key
        event = observation(facts, "audit_event")
        return ("PASS" if event.get("event_verified") is True else "NEEDS_REVIEW"), actual, expected, \
            "Fresh read-only audit event checked with binary audit viewer"
    if control == "5.1":
        actual = config.get("server_encryption_options", {})
        expected = {"internode_encryption": "all", "optional": False}
        if actual.get("internode_encryption", "none") != "all" or actual.get("optional", False) is not False:
            return "FAIL", actual, expected, "Internode TLS must cover all traffic and disallow plaintext"
        if options.get("tls", {}).get("require_client_auth") is True and actual.get("require_client_auth", False) is not True:
            return "FAIL", actual, {**expected, "require_client_auth": True}, "Peer client authentication is required by policy"
        if options.get("tls", {}).get("require_endpoint_verification") is True and actual.get("require_endpoint_verification", False) is not True:
            return "FAIL", actual, {**expected, "require_endpoint_verification": True}, "Cassandra peer hostname verification is required by policy"
        problem = protocol_problem(actual, options.get("tls", {}))
        if problem:
            return problem[0], actual, expected, problem[1]
        peers = observation(facts, "tls_peers")
        checks = peers.get("checks", [])
        verified = peers.get("complete") is True and bool(checks) and all(
            item.get("verified") is True and item.get("version") in actual.get("accepted_protocols", [actual.get("protocol")]) for item in checks)
        return ("PASS" if verified else "NEEDS_REVIEW"), {"config": actual, "peer_checks": checks}, expected, \
            "Configuration and verified node-to-node TLS handshakes checked"
    actual = config.get("client_encryption_options", {})
    expected = {"enabled": True, "optional": False}
    if actual.get("enabled", False) is not True or actual.get("optional", False) is not False:
        return "FAIL", actual, expected, "Client transport must require TLS"
    if options.get("tls", {}).get("require_client_auth") is True and actual.get("require_client_auth", False) is not True:
        return "FAIL", actual, {**expected, "require_client_auth": True}, "Client certificate authentication is required by policy"
    problem = protocol_problem(actual, options.get("tls", {}))
    if problem:
        return problem[0], actual, expected, problem[1]
    runtime = observation(facts, "client_tls")
    if runtime.get("tls_login_verified") is not True or runtime.get("plaintext_status") not in ("ACCEPTED", "REJECTED"):
        raise ValueError("TLS login or plaintext rejection was not established")
    return ("PASS" if runtime["plaintext_status"] == "REJECTED" else "FAIL"), actual, expected, \
        "CA/hostname-verified CQL login succeeded and plaintext native transport was tested"


def _check(control, target_node, policy=None, *, facts=None, run_id=None, policy_ref="policies/lab.yml", **kwargs):
    started = time.perf_counter()
    try:
        status, actual, expected, reason = evaluate(control, facts, policy or {})
    except (TypeError, ValueError, KeyError):
        status, actual, expected, reason = "ERROR", None, None, "Required node evidence is missing or collection failed"
    return result(control, target_node, status, actual, expected, reason,
                  run_id=run_id or "run-" + uuid.uuid4().hex, policy_ref=policy_ref,
                  evidence="Shared SSH collector: runtime/configuration and functional probes; sensitive values masked",
                  duration_ms=(time.perf_counter() - started) * 1000)


def check_4_1_logging_enabled(target_node, policy=None, **kwargs):
    return _check("4.1", target_node, policy, **kwargs)


def check_4_2_auditing_enabled(target_node, policy=None, **kwargs):
    return _check("4.2", target_node, policy, **kwargs)


def check_5_1_internode_encryption(target_node, policy=None, **kwargs):
    return _check("5.1", target_node, policy, **kwargs)


def check_5_2_client_encryption(target_node, policy=None, **kwargs):
    return _check("5.2", target_node, policy, **kwargs)


def run_all_checks(target_node, policy=None, *, facts=None, run_id=None, policy_ref="policies/lab.yml"):
    run_id = run_id or "run-" + uuid.uuid4().hex
    return [_check(control, target_node, policy, facts=facts, run_id=run_id, policy_ref=policy_ref)
            for control in CONTROLS]
