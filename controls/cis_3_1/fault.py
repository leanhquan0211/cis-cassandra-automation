"""Fault 3.1 bằng superuser thử NOLOGIN, không sửa quản trị hiện có."""

CAPABILITY = {
    "supported": True,
    "reason": "Tạo superuser thử NOLOGIN ngoài policy, giữ nguyên role thành viên",
    "signed_approval_required": True,
}

from cis_lab.fault_cql import role_plan, prepare_role


# Lập fault superuser theo ID plan, không thay role hoặc password có sẵn.
def plan(observation, policy):
    return role_plan(observation, policy, "3.1")


# Chuẩn bị đúng role thử của 3.1, không nhận câu lệnh CQL tùy ý.
def prepare(ctx, parameters):
    return prepare_role(parameters, "3.1")
