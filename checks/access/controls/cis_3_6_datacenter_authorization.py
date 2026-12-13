from ..common import IncompleteObservation
from ..policy import approved_roles_by_name, policy_problem, role_closures


def evaluate_datacenters(observations, policy, now=None):
    if not isinstance(observations, dict) or not observations:
        raise IncompleteObservation("No datacenter configuration observations")
    for observation in observations.values():
        if (not isinstance(observation, dict) or observation.get("error")
                or observation.get("service_active") is not True):
            raise IncompleteObservation("Datacenter collection failed or Cassandra service is not active")
    actual = {"nodes": observations}
    problem = policy_problem(policy, now)
    if problem:
        return "NEEDS_REVIEW", actual, None, problem
    access = policy["access"]
    if access.get("network_authorizer") != "CassandraNetworkAuthorizer" or access.get("datacenter_authorization_enabled") is not True:
        return "NEEDS_REVIEW", actual, None, "Policy must require CassandraNetworkAuthorizer"
    expected = {
        "network_authorizer": "CassandraNetworkAuthorizer",
        "authenticator": "PasswordAuthenticator",
    }
    loaded = [node for node in observations.values() if node.get("config_loaded") is True]
    if any(node.get(key) != value for node in loaded for key, value in expected.items()):
        return "FAIL", actual, expected, "Running configuration does not enable datacenter authorization and password authentication"
    if len(loaded) != len(observations):
        return "NEEDS_REVIEW", actual, expected, "Cannot establish the config loaded by every Cassandra process"
    probe = datacenter_probe_policy(policy)
    if probe is None:
        return "NEEDS_REVIEW", actual, expected, "Configuration checked; a policy-approved non-superuser and two datacenters are needed for runtime evidence"
    expected.update(probe)
    allowed_dc = probe["allowed_datacenter"]
    denied_dc = probe["denied_datacenter"]
    covered_datacenters = {node.get("datacenter") for node in loaded}
    if not {allowed_dc, denied_dc} <= covered_datacenters:
        return "NEEDS_REVIEW", actual, expected, "Configuration checked; both policy datacenters must be observed"
    host_ids = {node.get("host_id") for node in loaded}
    if (
        len(host_ids) != len(loaded)
        or None in host_ids
        or any(not host_ids <= set(node.get("cluster_hosts", [])) for node in loaded)
    ):
        return "NEEDS_REVIEW", actual, expected, "Endpoint identity and common cluster membership must be established"

    expected_by_dc = {allowed_dc: "ALLOWED", denied_dc: "DATACENTER_DENIED"}
    selected = [node for node in loaded if node.get("datacenter") in expected_by_dc]
    if any(node.get("probe_role") != probe["role"] for node in selected):
        return "NEEDS_REVIEW", actual, expected, "Private probe login for the policy role is missing"
    if any(node.get("probe_status") not in ("ALLOWED", "DATACENTER_DENIED") for node in selected):
        raise IncompleteObservation("A datacenter login/query failed without a datacenter-specific denial")
    if any(node["probe_status"] != expected_by_dc[node["datacenter"]] for node in selected):
        return "FAIL", actual, expected, "Datacenter probe outcomes differ from policy"
    return "PASS", actual, expected, "CQL allowed the policy role in the allowed DC and denied it in the restricted DC"


def datacenter_probe_policy(policy):
    if not isinstance(policy, dict) or not isinstance(policy.get("access"), dict):
        return None
    probe = policy["access"].get("datacenter_probe")
    if not isinstance(probe, dict):
        return None
    role, allowed, denied = (probe.get(key) for key in ("role", "allowed_datacenter", "denied_datacenter"))
    if not all(isinstance(name, str) and name.strip() for name in (role, allowed, denied)) or allowed == denied:
        return None
    approved = approved_roles_by_name(policy)
    if not approved or role not in approved or not approved[role]["can_login"]:
        return None
    closures = role_closures({"complete": True, "roles": list(approved.values())})[1]
    if any(approved[name]["is_superuser"] for name in closures[role]):
        return None
    return {"role": role, "allowed_datacenter": allowed, "denied_datacenter": denied}
