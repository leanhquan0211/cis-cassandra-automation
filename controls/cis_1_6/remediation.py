"""CIS 1.6 remediation. Explicit environment inputs, signed plan, then post-audit."""

CAPABILITY = {
    "supported": True,
    "reason": "Backend implemented for the documented Ubuntu 22.04 / Cassandra 4.0 lab scope",
    "signed_approval_required": True,
}

from cis_lab.remediation_support import require
import re


# Chọn dịch vụ và nguồn đồng bộ giờ được chỉ định.
def plan(data, policy, inputs=None):
    service = (inputs or {}).get("time_service", "chrony")
    require(
        service in {"chrony", "systemd-timesyncd"}, "Choose chrony or systemd-timesyncd"
    )
    servers = (inputs or {}).get("servers", [])
    require(
        isinstance(servers, list)
        and all(
            isinstance(s, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.:-]{0,252}", s)
            for s in servers
        ),
        "NTP sources must be plain approved hostnames/IPs",
    )
    return {"service": service, "servers": servers}


# Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi.
def prepare(ctx, parameters, inputs=None):
    return [{"type": "time_sync", **parameters}]
