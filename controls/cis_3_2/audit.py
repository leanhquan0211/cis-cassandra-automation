"""CIS 3.2. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide


# Thử credential mặc định sau khi chứng minh endpoint hoạt động.
def collect(ctx):
    return ctx.shared("default_password")


# Chỉ đạt khi credential mặc định bị từ chối vì xác thực.
def evaluate(data, policy):
    if data.get("known_login_succeeded") is not True or data.get(
        "default_login"
    ) not in {"AUTH_FAILED", "ACCEPTED"}:
        raise ValueError("Inconclusive default login test")
    return decide(
        data["default_login"] == "AUTH_FAILED",
        {"default_login": data["default_login"]},
        "Default credential rejected",
        "Thử đăng nhập mặc định trên endpoint đã xác minh hoạt động, giữ xác minh TLS",
    )
