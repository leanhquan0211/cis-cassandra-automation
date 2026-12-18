"""CIS 1.5 remediation. Explicit environment inputs, signed plan, then post-audit."""

CAPABILITY = {
    "supported": True,
    "reason": "Backend implemented for the documented Ubuntu 22.04 / Cassandra 4.0 lab scope",
    "signed_approval_required": True,
}

from cis_lab.remediation_support import identity_plan, require


# Lập thay đổi danh tính dịch vụ và loại bỏ đặc quyền không cần.
def plan(data, policy, inputs=None):
    inputs = inputs or {}
    result = identity_plan(data, policy, inputs)
    files = inputs.get("sudoers_files", [])
    require(
        isinstance(files, list)
        and all(
            isinstance(v, str)
            and (v == "/etc/sudoers" or v.startswith("/etc/sudoers.d/"))
            and ".." not in v
            for v in files
        ),
        "Invalid reviewed service sudoers paths",
    )
    return {**result, "sudoers_files": sorted(set(files))}


# Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi.
def prepare(ctx, parameters, inputs=None):
    return [
        {
            "type": "identity",
            **{k: parameters[k] for k in ("user", "group", "uid", "gid")},
        },
        {"type": "service_account", **parameters},
    ]
