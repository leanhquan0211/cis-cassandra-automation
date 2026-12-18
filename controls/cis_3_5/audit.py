"""CIS 3.5. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide, review
from cis_lab.control_utils import authorized_addresses


# Đọc cấu hình listen cùng socket và địa chỉ interface thực tế.
def collect(ctx):
    data = ctx.shared("network")
    return data


# Đối chiếu địa chỉ listen với interface/mạng được chấp thuận.
def evaluate(data, policy):
    config = data["config"]
    address = config.get("listen_address")
    interface = config.get("listen_interface")
    if address and interface:
        return decide(
            False,
            config,
            "One authorized listen address or interface",
            "Cấu hình đồng thời listen_address và listen_interface",
        )
    if address == "0.0.0.0":
        return decide(
            False,
            config,
            "Authorized non-wildcard interface",
            "listen_address là wildcard bị CIS cấm",
        )
    port = config.get("storage_port", 7000)
    if address:
        addresses = [address]
    else:
        addresses = []
        for s in data.get("sockets", []):
            if s.get("port") == port:
                addresses.append(s["address"])
    if not addresses:
        return review(
            config,
            "Authorized listen endpoint",
            "Cần xác định địa chỉ/interface lắng nghe thực tế",
        )
    try:
        good = authorized_addresses(addresses, policy)
    except ValueError:
        return review(
            {"addresses": addresses},
            "Approved interface",
            "Cần xác minh tên máy/interface và địa chỉ tương ứng",
        )
    if good is None:
        return review(
            {"addresses": addresses},
            "Approved networks/interfaces",
            "Chưa có căn cứ interface được chấp thuận",
        )
    return decide(
        good,
        {"addresses": addresses, "interface": interface},
        policy["access"]["allowed_node_networks"],
        "Đánh giá listen_address/listen_interface theo thủ tục CIS, không thêm yêu cầu RPC/CQL",
    )
