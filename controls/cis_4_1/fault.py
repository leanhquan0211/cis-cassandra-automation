"""Controlled real drift: disable ROOT logging, retaining a fenced recovery."""

from .remediation import render

CAPABILITY = {
    "supported": True,
    "reason": "Đặt ROOT OFF thật trên node được chọn, có watchdog phục hồi",
}


# Lập sai lệch thật được phép cho demo, chưa thay đổi node.
def plan(observation, policy):
    if str(observation["levels"]["ROOT"]).upper() == "OFF":
        raise ValueError("ROOT is already OFF")
    return {"loggers": ["ROOT"], "level": "OFF"}


# Chuẩn bị cấu hình fault trong phạm vi đã giới hạn.
def prepare(ctx, parameters):
    if parameters != {"loggers": ["ROOT"], "level": "OFF"}:
        raise ValueError("Only ROOT OFF fault is supported")
    path = ctx.logback_path()
    return {
        "files": {str(path): render(path.read_bytes(), {"ROOT": "OFF"})},
        "runtime_levels": {"ROOT": "OFF"},
        "restart": False,
    }
