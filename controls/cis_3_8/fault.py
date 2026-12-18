"""CIS 3.8: no safe automatic fault is registered for this control."""

CAPABILITY = {
    "supported": False,
    "reason": "Chưa hỗ trợ fault tự động trong phạm vi an toàn đã công bố",
}


# Lập sai lệch thật được phép cho demo, chưa thay đổi node.
def plan(observation, policy):
    raise NotImplementedError(CAPABILITY["reason"])
