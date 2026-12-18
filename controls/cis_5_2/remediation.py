"""CIS 5.2 remediation. Explicit environment inputs, signed plan, then post-audit."""

CAPABILITY = {
    "supported": True,
    "reason": "Backend implemented for the documented Ubuntu 22.04 / Cassandra 4.0 lab scope",
    "signed_approval_required": True,
}

from cis_lab.remediation_support import tls_plan


# Kiểm tra vật liệu TLS và đề xuất bắt buộc mã hóa client.
def plan(data, policy, inputs=None):
    return {"enabled": True, "optional": False, "materials": tls_plan(inputs or {})}


# Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi.
def prepare(ctx, parameters, inputs=None):
    return [{"type": "tls", "control_id": "5.2", **parameters}]
