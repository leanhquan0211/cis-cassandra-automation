"""CIS 1.5. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide, review


# Đọc danh tính tiến trình, nhóm, sudo và Linux capability.
def collect(ctx):
    return {**ctx.privileges(), "account": ctx.fact("account")}


# Phân biệt root, quyền quản trị và quyền cần người rà soát.
def evaluate(data, policy):
    service = data["service"]
    if service["active"] is not True or not service["pid"]:
        raise ValueError("No active Cassandra process")
    dangerous = {"root", "sudo", "wheel", "docker", "lxd", "disk"} & set(data["groups"])
    broad_capabilities = sum(1 << bit for bit in (1, 2, 6, 7, 19, 21))
    effective = data["capabilities"].get("CapEff", 0)
    if (
        service["uid"] == 0
        or data.get("sudo_admin_grant") is True
        or effective & broad_capabilities
    ):
        return decide(
            False,
            data,
            "Non-root service without administrative privileges",
            "Tài khoản dịch vụ có root hoặc đặc quyền cần loại bỏ",
        )
    if (
        dangerous
        or data.get("sudo_grants_present") is True
        or any(data["capabilities"].values())
    ):
        return review(
            data,
            "Least privileges needed for the service",
            "Cần xác minh quyền nhóm, sudo giới hạn hoặc capability có cần thiết hay quá mức",
        )
    if data.get("sudo_review_complete") is not True:
        return review(
            data,
            "Complete OS privilege evidence",
            "Chưa xác lập đầy đủ quyền sudo/capability",
        )
    return decide(
        service["is_cassandra"] is True,
        data,
        "Non-root, non-privileged Cassandra process",
        "Đã kiểm tra tiến trình, nhóm đặc quyền, sudo và capability",
    )
