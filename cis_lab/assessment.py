"""Prepare cached, read-only module observations from one shared SSH transport."""
def capture(collector, target, kind):
    try:
        return collector.collect(target, kind)
    except Exception as error:
        return {"error": getattr(error, "code", type(error).__name__)}


def collect_assessment(collector, nodes, modules):
    observations = {}
    for target in nodes:
        kinds = {"settings"} if set(modules) & {"auth", "observability_tls"} else set()
        if "auth" in modules or "access" in modules:
            kinds.add("roles")
        if "auth" in modules:
            kinds.add("default_password")
        if "access" in modules:
            kinds.update(("network", "datacenter"))
        if "observability_tls" in modules:
            kinds.update(("logging", "audit_event", "tls_peers", "client_tls"))
        observations[target] = {kind: capture(collector, target, kind) for kind in sorted(kinds)}
    return observations


def cluster_roles(observations, expected_name=None):
    roles = [node.get("roles", {"error": "NO_ROLE_OBSERVATION"}) for node in observations.values()]
    if any(row.get("error") for row in roles):
        return {"error": "INCOMPLETE_CLUSTER_ROLE_COLLECTION"}
    names = {row.get("cluster_name") for row in roles}
    hosts = {row.get("host_id") for row in roles}
    if (None in names or len(names) != 1 or (expected_name is not None and names != {expected_name})
            or None in hosts or len(hosts) != len(roles)
            or any(not hosts <= set(row.get("cluster_hosts", [])) for row in roles)):
        return {"error": "CLUSTER_MEMBERSHIP_NOT_ESTABLISHED"}
    baseline = {key: roles[0].get(key) for key in ("roles", "permissions")}
    if any({key: row.get(key) for key in baseline} != baseline for row in roles):
        return {"error": "ROLE_OBSERVATIONS_DIFFER_BETWEEN_NODES"}
    return {**roles[0], "evidence": "All selected pinned CQL endpoints: matching role/permission inventories and common cluster membership"}
