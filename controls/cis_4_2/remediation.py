"""Only change audit_logging_options.enabled, preserving every other key."""

from copy import deepcopy
import yaml
from config.render import merge_cassandra_yaml

CAPABILITY = {
    "supported": True,
    "reason": "Bật audit_logging_options.enabled theo CIS, restart có kiểm soát",
}


# Chỉ lập thao tác bật audit nếu hiện chưa enabled.
def plan(observation, policy, inputs=None):
    if observation.get("enabled") is True:
        raise ValueError("Audit is already enabled")
    return {"enabled": True}


# Tạo nội dung YAML chỉ đổi cờ audit, không ghi file tại đây.
def candidate(ctx, enabled):
    base = ctx.config()
    audit = deepcopy(base.get("audit_logging_options", {}))
    audit["enabled"] = enabled
    changed = merge_cassandra_yaml(base, {"audit_logging_options": audit}, "TV4")
    return {
        "files": {
            "/etc/cassandra/cassandra.yaml": yaml.safe_dump(
                changed, sort_keys=False
            ).encode()
        },
        "runtime_levels": {},
        "restart": True,
    }


# Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi.
def prepare(ctx, parameters):
    if parameters != {"enabled": True}:
        raise ValueError("Invalid audit repair")
    return candidate(ctx, True)
