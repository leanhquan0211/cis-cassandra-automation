"""Fault 3.3 bằng role thử dư thừa, không đăng nhập và không có quyền dữ liệu."""

CAPABILITY = {
    "supported": True,
    "reason": "Tạo role thử NOLOGIN/NOSUPERUSER không cần thiết theo policy",
    "signed_approval_required": True,
}

from cis_lab.fault_cql import role_plan, prepare_role


# Lập fault role dư theo ID plan, không cấp quyền trên dữ liệu ứng dụng.
def plan(observation, policy):
    return role_plan(observation, policy, "3.3")


# Chuẩn bị đúng role thử của 3.3, giữ LOGIN và SUPERUSER đều false.
def prepare(ctx, parameters):
    return prepare_role(parameters, "3.3")
