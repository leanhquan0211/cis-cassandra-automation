"""CIS 5.1 remediation. Explicit environment inputs, signed plan, then post-audit."""

CAPABILITY = {
    "supported": True,
    "reason": "Backend implemented for the documented Ubuntu 22.04 / Cassandra 4.0 lab scope",
    "signed_approval_required": True,
}

from cis_lab.remediation_support import tls_plan


# Kiểm tra vật liệu TLS và mô tả ba pha mã hóa liên node.
def plan(data, policy, inputs=None):
    return {
        "internode_encryption": "all",
        "materials": tls_plan(inputs or {}),
        "rollout": ["accept", "encrypt", "enforce"],
    }


# Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi.
def prepare(ctx, parameters, inputs=None):
    return [{"type": "tls", "control_id": "5.1", **parameters}]
