"""Evidence validation and environment decisions, without control verdicts."""

from datetime import datetime, timezone
from ipaddress import ip_address, ip_network
from cis_lab.model import review, decide
import hashlib
import json


# Kiểm tra hồ sơ policy có người duyệt và còn trong hạn.
def approved(policy):
    try:
        stamp = datetime.fromisoformat(policy["approved_at"].replace("Z", "+00:00"))
        due = datetime.fromisoformat(policy["review_due"]).date()
        return (
            bool(policy["approved_by"].strip())
            and stamp.tzinfo is not None
            and stamp <= datetime.now(timezone.utc)
            and due >= datetime.now(timezone.utc).date()
        )
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


# Kiểm tra role inventory đầy đủ trước khi tạo ánh xạ theo tên.
def roles(data):
    if data.get("complete") is not True or not isinstance(data.get("roles"), list):
        raise ValueError("Incomplete role inventory")
    result = {}
    for role in data["roles"]:
        if role["role"] in result or any(
            type(role[k]) is not bool for k in ("can_login", "is_superuser")
        ):
            raise ValueError("Malformed roles")
        if not isinstance(role["member_of"], list):
            raise ValueError("Missing memberships")
        result[role["role"]] = role
    if not result:
        raise ValueError("Empty role inventory")
    return result


# Tính toàn bộ role tổ tiên, phát hiện chu trình và role bị thiếu.
def closures(by_name):
    result = {}

    # Duyệt một nhánh kế thừa role và lưu kết quả để dùng lại.
    def visit(name, path):
        if name in path or name not in by_name:
            raise ValueError("Invalid membership graph")
        if name not in result:
            result[name] = {name}.union(
                *(visit(parent, path | {name}) for parent in by_name[name]["member_of"])
            )
        return result[name]

    for name in by_name:
        visit(name, set())
    return result


# Đọc danh sách role đã duyệt, thiếu căn cứ thì trả None.
def approved_roles(policy):
    items = policy.get("access", {}).get("approved_roles")
    if not approved(policy) or not isinstance(items, list) or not items:
        return None
    result = {}
    for r in items:
        result[r["role"]] = r
    if len(result) != len(items):
        raise ValueError("Duplicate approved role")
    return result


# Kiểm tra một tài nguyên được duyệt có bao phủ tài nguyên thực tế.
def resource_contains(allowed, observed):
    if allowed == observed:
        return True
    if allowed == "data/all":
        return observed.startswith("data/")
    if allowed == "roles/all":
        return observed.startswith("roles/")
    if allowed.startswith("data/keyspace/"):
        keyspace = allowed.split("/")[-1]
        return observed.startswith("data/table/" + keyspace + "/")
    return False


# Chuẩn hóa và băm danh tính cụm cùng role/quyền hiện có.
def role_state_sha256(observation):
    value = {}
    for key in ("host_id", "cluster_name", "cassandra_version", "roles", "permissions"):
        value[key] = observation[key]
    value["roles"] = sorted(value["roles"], key=lambda r: r["role"])
    value["permissions"] = sorted(
        value["permissions"], key=lambda r: (r["role"], r["resource"], r["permission"])
    )
    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode()
    ).hexdigest()


# Đối chiếu phiên bản với hồ sơ cập nhật và revision distro.
def version_review(data, policy, control):
    platform = policy.get("platform", {})
    entry = platform.get("update_review", {}).get(control, {})
    expected = entry.get("baseline_version")
    if not expected:
        return review(
            data,
            "Supported, updated and compatible release",
            "Cần căn cứ rà soát phiên bản tương thích và còn hỗ trợ theo CIS",
        )
    observed = data["version"]
    if observed != expected:
        return review(
            data,
            expected,
            "Phiên bản thực tế chưa được hồ sơ rà soát hiện hành bao phủ",
        )
    try:
        begin = datetime.fromisoformat(entry["reviewed_at"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(entry["expires_at"].replace("Z", "+00:00"))
        valid = (
            begin.tzinfo is not None
            and end.tzinfo is not None
            and begin <= datetime.now(timezone.utc) < end
            and bool(entry["source_url"].strip())
            and bool(entry["approved_by"].strip())
        )
    except (KeyError, TypeError, ValueError, AttributeError):
        valid = False
    if valid and entry.get("current") is False:
        return decide(
            False,
            data,
            "Updated, supported and compatible release",
            "Hồ sơ rà soát xác định phiên bản này đã cũ hoặc không còn hỗ trợ/tương thích",
        )
    if not valid or entry.get("current") is not True:
        return review(
            data,
            expected,
            "Thiếu hoặc hết hiệu lực căn cứ hỗ trợ/cập nhật của phiên bản",
        )
    if control == "1.3" and platform.get("python_security"):
        requirement = platform["python_security"]
        evidence = data.get("ubuntu_packages", {})
        if evidence.get("ok") is not True:
            raise ValueError("Missing distribution package evidence")
        good = data.get("executable") == requirement["executable"] and all(
            evidence.get("versions", {}).get(k) == v
            for k, v in requirement["packages"].items()
        )
        return decide(
            good,
            data,
            requirement,
            "Đối chiếu bản sửa đổi gói phân phối với hồ sơ cập nhật được rà soát",
        )
    return decide(
        True,
        data,
        expected,
        "Phiên bản khớp hồ sơ cập nhật, hỗ trợ và tương thích đã rà soát",
    )


# Kiểm tra mọi IP quan sát thuộc mạng/interface được duyệt.
def authorized_addresses(addresses, policy):
    networks = policy.get("access", {}).get("allowed_node_networks")
    if not approved(policy) or not isinstance(networks, list) or not networks:
        return None
    allowed = [ip_network(network) for network in networks]
    return all(
        any(ip_address(address) in network for network in allowed)
        for address in addresses
    )
