"""CIS 3.6 remediation. Explicit environment inputs, signed plan, then post-audit."""

CAPABILITY = {
    "supported": True,
    "reason": "Backend implemented for the documented Ubuntu 22.04 / Cassandra 4.0 lab scope",
    "signed_approval_required": True,
}

from cis_lab.remediation_support import require, yaml_operation


# Chỉ bật phân quyền DC sau khi đã có PasswordAuthenticator.
def plan(data, policy, inputs=None):
    require(
        str(data.get("authenticator", "")).split(".")[-1] == "PasswordAuthenticator",
        "Enable 2.1 and audit again before enabling datacenter authorization",
    )
    return {"network_authorizer": "CassandraNetworkAuthorizer"}


# Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi.
def prepare(ctx, parameters, inputs=None):
    return [yaml_operation("TV3", parameters)]
