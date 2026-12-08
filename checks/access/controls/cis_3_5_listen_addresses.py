import ipaddress

from ..common import IncompleteObservation
from ..policy import policy_problem


def evaluate_network(observation, policy, now=None):
    if not isinstance(observation, dict) or observation.get("complete") is not True:
        raise IncompleteObservation("Network collection is incomplete")
    config, sockets = observation.get("config"), observation.get("sockets")
    if not isinstance(config, dict) or not isinstance(sockets, list):
        raise IncompleteObservation("Missing runtime config or listening sockets")
    if observation.get("service_active") is not True:
        raise IncompleteObservation("Cassandra service is not active")
    problem = policy_problem(policy, now)
    if problem:
        return "NEEDS_REVIEW", config, None, problem
    access = policy["access"]
    networks = access.get("allowed_node_networks")
    if not isinstance(networks, list) or not networks:
        return "NEEDS_REVIEW", config, None, "Approved network policy is missing"
    try:
        approved_networks = [ipaddress.ip_network(cidr, strict=True) for cidr in networks]
    except (ValueError, TypeError):
        return "NEEDS_REVIEW", config, None, "Invalid approved CIDR"
    if observation.get("config_loaded") is not True:
        return "NEEDS_REVIEW", config, networks, "Cannot establish that the running process loaded the observed config"
    transports = (
        ("listen_address", "listen_interface", "storage_port", 7000),
        ("rpc_address", "rpc_interface", "native_transport_port", 9042),
    )
    if any(config.get(address) and config.get(interface) for address, interface, _, _ in transports):
        return "FAIL", config, networks, "Both address and interface are configured for the same transport"
    forbidden_addresses = access.get("disallowed_listen_addresses", ["0.0.0.0", "::"])
    interfaces = observation.get("interfaces", {})

    def configured_addresses(address_key, interface_key):
        if config.get(address_key):
            return [config[address_key]]
        if config.get(interface_key):
            return interfaces.get(config[interface_key], [])
        return []
    def address_is_approved(value):
        try:
            ip = ipaddress.ip_address(value.split("%", 1)[0])
        except (ValueError, AttributeError):
            return False
        return (
            value not in forbidden_addresses
            and not ip.is_unspecified
            and any(ip in network for network in approved_networks if network.version == ip.version)
        )

    violations = []
    for address_key, interface_key, port_key, default_port in transports:
        configured = configured_addresses(address_key, interface_key)
        port = config.get(port_key, default_port)
        if type(port) is not int or not 1 <= port <= 65535:
            raise IncompleteObservation("Invalid observed transport port")

        if config.get(address_key):
            approved_config = all(address_is_approved(ip) for ip in configured)
        else:
            approved_config = any(address_is_approved(ip) for ip in configured)
        if not configured or not approved_config:
            violations.append({"kind": "unapproved_config_bind", "field": address_key, "addresses": configured})

        listening = [socket.get("address") for socket in sockets if socket.get("port") == port]
        if not listening or any(not address_is_approved(ip) or ip not in configured for ip in listening):
            violations.append({
                "kind": "runtime_bind_mismatch",
                "port": port,
                "observed": listening,
                "configured": configured,
            })

    actual = {"config": config, "sockets": sockets, "violations": violations}
    expected = {"allowed_node_networks": networks}
    if violations:
        return "FAIL", actual, expected, "Unapproved or inconsistent runtime bind"
    return "PASS", actual, expected, "Config and active sockets use approved private interfaces"
