"""Controlled real drift: disable audit on one selected lab node."""

from .remediation import candidate

CAPABILITY = {
    "supported": True,
    "reason": "Tắt audit thật trên node đã chọn, restart và có watchdog phục hồi",
}


# Lập sai lệch thật được phép cho demo, chưa thay đổi node.
def plan(observation, policy):
    if observation.get("enabled") is not True:
        raise ValueError("Audit is already disabled")
    return {"enabled": False}


# Chuẩn bị cấu hình fault trong phạm vi đã giới hạn.
def prepare(ctx, parameters):
    if parameters != {"enabled": False}:
        raise ValueError("Invalid audit fault")
    return candidate(ctx, False)
