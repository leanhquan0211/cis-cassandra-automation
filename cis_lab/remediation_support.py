"""Validated remediation inputs and small declarative operation constructors.

Plans contain references to secret names, never secret values. Policy decisions
remain environment input; this module does not make compliance decisions.
"""

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlparse
from cis_lab.control_utils import approved, roles, closures, approved_roles

PROTECTED_LINUX = frozenset({"root", "labadmin", "tv1", "tv2", "tv3", "tv4"})
PROTECTED_ROLES = frozenset(
    {"lab_dba", "tv1_audit", "tv2_audit", "tv3_audit", "tv4_audit"}
)
CQL_CONTROLS = frozenset({"3.1", "3.2", "3.3", "3.7", "3.8"})


class RemediationInputError(ValueError):
    """A public, fixed diagnostic suitable for an incomplete plan."""


# Dừng kế hoạch/thao tác khi điều kiện an toàn không đạt.
def require(value, message):
    if not value:
        raise RemediationInputError(message)


# Kiểm tra tên định danh trước khi dùng trong thao tác.
def identifier(value):
    require(
        isinstance(value, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", value),
        "Invalid simple identifier",
    )
    return value


# Kiểm tra user/group dịch vụ và chặn danh tính được bảo vệ.
def service_identity(policy):
    platform = policy.get("platform", {})
    user = identifier(platform.get("dedicated_user"))
    group = identifier(platform.get("dedicated_group"))
    require(
        user not in PROTECTED_LINUX
        and group not in PROTECTED_LINUX | {"sudo", "wheel", "docker", "lxd", "disk"},
        "Protected or privileged service identity",
    )
    return user, group


# Đọc JSON riêng tư, từ chối khóa trùng và đầu vào bí mật trong Git.
def load_inputs(path=None):
    if not path:
        return {}
    import os

    p = Path(path).expanduser()
    require(not p.is_symlink(), "Private remediation inputs must not be a symlink")
    with p.open(encoding="utf-8") as stream:
        info = os.fstat(stream.fileno())
        require(
            os.name == "nt"
            or (info.st_uid == os.getuid() and not info.st_mode & 0o077),
            "Remediation inputs must be owned privately, mode 0600",
        )

        # Từ chối khóa JSON trùng khi đọc đầu vào.
        def unique(pairs):
            result = {}
            for key, value in pairs:
                require(key not in result, "Duplicate remediation input key")
                result[key] = value
            return result

        document = json.load(stream, object_pairs_hook=unique)
    require(
        isinstance(document, dict) and document.get("schema_version") == "1.0",
        "Expected remediation inputs schema 1.0",
    )
    require(
        not set(document) - {"schema_version", "controls", "nodes", "secrets"},
        "Unknown remediation input section",
    )
    require(
        all(
            isinstance(document.get(k, {}), dict)
            for k in ("controls", "nodes", "secrets")
        ),
        "Invalid remediation input sections",
    )
    require(
        all(
            isinstance(k, str) and isinstance(v, str)
            for k, v in document.get("secrets", {}).items()
        ),
        "Secret values must be strings",
    )
    json.dumps(document, allow_nan=False)
    if document.get("secrets"):
        require(
            not p.resolve().is_relative_to(Path(__file__).resolve().parents[1]),
            "Secret-bearing remediation inputs must stay outside the repository",
        )
    from cis_lab.registry import CONTROLS

    require(
        not set(document.get("controls", {})) - set(CONTROLS),
        "Unknown control in remediation inputs",
    )
    from jsonschema import Draft7Validator

    schema = json.loads(
        (
            Path(__file__).resolve().parents[1] / "schemas/remediation-inputs.json"
        ).read_text()
    )
    require(
        not list(Draft7Validator(schema).iter_errors(document)),
        "Private remediation inputs do not match their schema",
    )
    return document


# Bổ sung quản trị thay thế khi thao tác CQL cần danh tính khác.
def administrator(result, inputs, policy):
    if not inputs.get("administrator"):
        return result
    name = identifier(inputs["administrator"])
    require(
        approved(policy)
        and name in policy.get("auth", {}).get("approved_superusers", [])
        and name != "cassandra",
        "Use an approved replacement administrator",
    )
    return {
        **result,
        "administrator": name,
        "administrator_password_secret": secret_ref(
            inputs, "administrator_password_secret"
        ),
    }


# Ghép tùy chọn chung và tùy chọn riêng cho node/tiêu chí.
def options(document, cid, target=None, node=None):
    global_values = document.get("controls", {}).get(cid, {})
    local = document.get("nodes", {}).get(target, {}).get("controls", {}).get(cid, {})
    require(
        isinstance(global_values, dict) and isinstance(local, dict),
        "Control inputs must be mappings",
    )
    return {
        **deepcopy(global_values),
        **deepcopy(local),
        "_node": dict(node or {}),
        "_target": target,
        "_secrets": document.get("secrets", {}),
    }


# Kiểm tra tham chiếu tới secret mà không đưa giá trị vào plan.
def secret_ref(inputs, field):
    name = inputs.get(field)
    require(
        isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", name),
        "Missing secret reference: " + field,
    )
    value = inputs.get("_secrets", {}).get(name)
    require(
        isinstance(value, str)
        and len(value) >= 16
        and not any(ord(c) < 32 for c in value),
        "Supply a private secret of at least 16 characters: " + field,
    )
    require(value != "cassandra", "Default password is not an acceptable new secret")
    return name


# Lấy secret tại thời điểm thực thi sau khi kiểm tính hợp lệ.
def resolve_secret(document, name):
    value = document.get("secrets", {}).get(name)
    require(
        isinstance(value, str)
        and len(value) >= 16
        and not any(ord(c) < 32 for c in value),
        "Missing or invalid private secret",
    )
    return value


# Băm biểu diễn JSON ổn định của một đối tượng.
def sha_object(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


# Kiểm đường dẫn và SHA256 của vật liệu được cung cấp.
def file_reference(value):
    require(
        isinstance(value, dict) and set(value) == {"path", "sha256"},
        "A node file needs path and SHA256",
    )
    path = value["path"]
    require(
        isinstance(path, str)
        and path.startswith("/")
        and "\x00" not in path
        and ".." not in Path(path).parts,
        "Invalid absolute node file path",
    )
    require(
        isinstance(value["sha256"], str)
        and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]),
        "Invalid file SHA256",
    )
    return dict(value)


# Mô tả user/group dịch vụ và UID/GID cần thiết.
def identity_plan(observation, policy, inputs):
    require(approved(policy), "Service identity needs an approved environment policy")
    user, group = service_identity(policy)
    account = observation.get("account", observation)
    uid = inputs.get("uid", account.get("uid"))
    gid = inputs.get("gid", account.get("group_gid"))
    require(
        type(uid) is int
        and 1 <= uid <= 2147483647
        and type(gid) is int
        and 1 <= gid <= 2147483647,
        "Supply an unused service UID and GID when the account/group is absent",
    )
    return {"user": user, "group": group, "uid": uid, "gid": gid}


# Kiểm hồ sơ phiên bản, artifact và tương thích trước nâng bản.
def release_plan(data, policy, inputs, cid):
    entry = policy.get("platform", {}).get("update_review", {}).get(cid, {})
    require(
        approved(policy) and entry.get("current") is True,
        "A supported compatible release needs an approved current review",
    )
    try:
        begin = datetime.fromisoformat(entry["reviewed_at"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(entry["expires_at"].replace("Z", "+00:00"))
        valid = (
            begin <= datetime.now(timezone.utc) < end
            and entry["source_url"]
            and entry["approved_by"]
        )
    except (KeyError, ValueError, TypeError):
        valid = False
    require(valid, "Release review is absent or expired")
    version = entry.get("baseline_version")
    require(isinstance(version, str), "Missing reviewed target version")
    if cid == "1.3":
        security = policy.get("platform", {}).get("python_security", {})
        packages = security.get("packages", {})
        allowed = {
            "python3.10",
            "python3.10-minimal",
            "libpython3.10-minimal",
            "libpython3.10-stdlib",
        }
        require(
            security.get("os") == "ubuntu"
            and security.get("os_version") == "22.04"
            and set(packages) == allowed,
            "Python backend requires reviewed Ubuntu 22.04 Python 3.10 distro packages",
        )
        require(
            all(
                isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9.+:~_-]+", v)
                for v in packages.values()
            ),
            "Invalid package revision",
        )
        return {
            "kind": "python_packages",
            "version": version,
            "packages": packages,
            "executable": security["executable"],
        }
    require(
        (cid == "1.2" and version.startswith("1.8.0_"))
        or (cid == "1.4" and version.startswith("4.0.")),
        "Only reviewed Java 8 / Cassandra 4.0 upgrades are supported",
    )
    if cid == "1.4":
        require(
            re.fullmatch(r"4\.0\.\d+", data["version"] or "")
            and tuple(map(int, version.split(".")))
            >= tuple(map(int, data["version"].split("."))),
            "Cassandra backend only upgrades within 4.0; no downgrade or major migration",
        )
    artifact = inputs.get("artifact", {})
    require(
        isinstance(artifact, dict) and set(artifact) == {"url", "sha256"},
        "Supply the reviewed release HTTPS URL and SHA256",
    )
    url = urlparse(artifact["url"])
    require(
        url.scheme == "https"
        and url.hostname
        and not url.username
        and not url.password
        and not url.fragment,
        "Release URL must be HTTPS without embedded credentials",
    )
    require(
        re.fullmatch(r"[0-9a-f]{64}", artifact["sha256"] or ""),
        "Release artifact needs a SHA256 digest",
    )
    return {
        "kind": "java_release" if cid == "1.2" else "cassandra_release",
        "version": version,
        "artifact": artifact,
    }


# Tạo mô tả ghép YAML theo đúng owner namespace.
def yaml_operation(owner, values, remove=()):
    from config.render import NAMESPACE_OWNERSHIP

    require(
        all(NAMESPACE_OWNERSHIP.get(k) == owner for k in [*values, *remove]),
        "Cross-namespace remediation refused",
    )
    return {"type": "yaml", "owner": owner, "values": values, "remove": list(remove)}


# Đổi tài nguyên chuẩn hóa thành CQL đã kiểm tra.
def cql_resource(resource):
    if resource == "data/all":
        return "ALL KEYSPACES"
    if resource == "roles/all":
        return "ALL ROLES"
    bits = resource.split("/")
    if len(bits) == 3 and bits[:2] == ["data", "keyspace"]:
        return 'KEYSPACE "' + identifier(bits[2]) + '"'
    if len(bits) == 4 and bits[:2] == ["data", "table"]:
        return 'TABLE "' + identifier(bits[2]) + '"."' + identifier(bits[3]) + '"'
    if len(bits) == 2 and bits[0] == "roles":
        return 'ROLE "' + identifier(bits[1]) + '"'
    raise RemediationInputError(
        "Resource needs a reviewed supported mapping, no raw CQL accepted"
    )


# Đối chiếu role thực tế với policy đủ căn cứ.
def cql_inventory(data, policy):
    observed = roles(data)
    expected = approved_roles(policy)
    require(
        expected is not None
        and policy.get("access", {}).get("closed_world_permissions") is True,
        "Review the complete role/permission policy first",
    )
    closures(observed)
    closures(expected)
    return observed, expected


# Chặn thay đổi role thành viên, owner và quyền kế thừa liên quan.
def protect_role(name, observed):
    identifier(name)
    dependencies = closures(observed)
    require(name not in PROTECTED_ROLES, "Member/owner audit role is protected")
    require(
        not any(name in dependencies[p] for p in PROTECTED_ROLES if p in dependencies),
        "The change would affect a protected role through inheritance",
    )


# Kiểm vật liệu cert/key/CA và tham chiếu mật khẩu store.
def tls_plan(inputs):
    result = {}
    for key in ("certificate", "private_key", "ca_certificate"):
        result[key] = file_reference(inputs.get(key))
    result["store_password_secret"] = secret_ref(inputs, "store_password_secret")
    if inputs.get("private_key_password_secret"):
        result["private_key_password_secret"] = secret_ref(
            inputs, "private_key_password_secret"
        )
    return result
