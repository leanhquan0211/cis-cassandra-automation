"""CIS 1.1 remediation. Explicit environment inputs, signed plan, then post-audit."""

CAPABILITY = {
    "supported": True,
    "reason": "Backend implemented for the documented Ubuntu 22.04 / Cassandra 4.0 lab scope",
    "signed_approval_required": True,
}

from cis_lab.remediation_support import identity_plan


# Kiểm tra UID/GID và lập thao tác tạo tài khoản dịch vụ riêng.
def plan(data, policy, inputs=None):
    return identity_plan(data, policy, inputs or {})


# Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi.
def prepare(ctx, parameters, inputs=None):
    return [{"type": "identity", **parameters}]
