"""CIS 2.1 remediation. Explicit environment inputs, signed plan, then post-audit."""

CAPABILITY = {
    "supported": True,
    "reason": "Backend implemented for the documented Ubuntu 22.04 / Cassandra 4.0 lab scope",
    "signed_approval_required": True,
}

from cis_lab.remediation_support import yaml_operation


# Đề xuất bật PasswordAuthenticator trong namespace TV2.
def plan(data, policy, inputs=None):
    return {"authenticator": "PasswordAuthenticator"}


# Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi.
def prepare(ctx, parameters, inputs=None):
    return [yaml_operation("TV2", parameters)]
