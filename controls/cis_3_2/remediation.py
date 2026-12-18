"""CIS 3.2 remediation. Explicit environment inputs, signed plan, then post-audit."""

CAPABILITY = {
    "supported": True,
    "reason": "Backend implemented for the documented Ubuntu 22.04 / Cassandra 4.0 lab scope",
    "signed_approval_required": True,
}

from cis_lab.remediation_support import secret_ref, require, identifier


# Chọn quản trị thay thế và tham chiếu mật khẩu mới của cassandra.
def plan(data, policy, inputs=None):
    inputs = inputs or {}
    admin = identifier(inputs.get("administrator"))
    require(
        admin != "cassandra"
        and admin in policy.get("auth", {}).get("approved_superusers", []),
        "Select an approved replacement administrator before rotating the default password",
    )
    return {
        "administrator": admin,
        "administrator_password_secret": secret_ref(
            inputs, "administrator_password_secret"
        ),
        "operations": [
            {
                "operation": "password",
                "role": "cassandra",
                "password_secret": secret_ref(inputs, "password_secret"),
            }
        ],
    }


# Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi.
def prepare(ctx, parameters, inputs=None):
    return [{"type": "cql", **parameters}]
