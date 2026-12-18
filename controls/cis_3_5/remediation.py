"""CIS 3.5 remediation. Explicit environment inputs, signed plan, then post-audit."""

CAPABILITY = {
    "supported": True,
    "reason": "Backend implemented for the documented Ubuntu 22.04 / Cassandra 4.0 lab scope",
    "signed_approval_required": True,
}

from ipaddress import ip_address, ip_network
from cis_lab.remediation_support import require, approved, yaml_operation


# Chọn IP listen đã duyệt và bỏ listen_interface xung đột.
def plan(data, policy, inputs=None):
    inputs = inputs or {}
    address = inputs.get("listen_address", inputs.get("_node", {}).get("ansible_host"))
    require(approved(policy), "Review authorized interfaces first")
    try:
        ip = ip_address(address)
        networks = [ip_network(n) for n in policy["access"]["allowed_node_networks"]]
    except (ValueError, TypeError, KeyError):
        raise ValueError("Supply the approved node listen IP") from None
    require(
        not ip.is_unspecified and any(ip in n for n in networks),
        "Listen IP is not within the approved networks",
    )
    return {"listen_address": str(ip), "remove": ["listen_interface"]}


# Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi.
def prepare(ctx, parameters, inputs=None):
    return [
        yaml_operation(
            "TV3",
            {"listen_address": parameters["listen_address"]},
            parameters["remove"],
        )
    ]
