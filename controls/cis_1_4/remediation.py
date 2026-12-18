"""CIS 1.4 remediation. Explicit environment inputs, signed plan, then post-audit."""

CAPABILITY = {
    "supported": True,
    "reason": "Backend implemented for the documented Ubuntu 22.04 / Cassandra 4.0 lab scope",
    "signed_approval_required": True,
}

from cis_lab.remediation_support import release_plan


# Ràng buộc artifact Cassandra 4.0 với SHA256 và điều kiện nâng bản.
def plan(data, policy, inputs=None):
    return release_plan(data, policy, inputs or {}, "1.4")


# Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi.
def prepare(ctx, parameters, inputs=None):
    return [{"type": "release", **parameters}]
