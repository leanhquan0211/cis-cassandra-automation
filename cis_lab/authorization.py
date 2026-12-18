"""Trusted signed change approvals, separate from CIS assessment decisions."""

from datetime import datetime, timezone
import hashlib
import json
import re
import subprocess

NAMESPACE = "cis-cassandra-change-v2"


# Tạo biểu mẫu chưa duyệt, gắn với hash của đúng plan.
def template(plan_bytes):
    return {
        "schema_version": "2.0",
        "plan_sha256": hashlib.sha256(plan_bytes).hexdigest(),
        "approved_by": "",
        "approved_at_utc": "",
        "expires_at_utc": "",
        "reason": "",
        "test_only": True,
    }


# Xác minh chữ ký, người ký, thời hạn và plan được phê duyệt.
def verify(plan_bytes, approval_bytes, signature, allowed_signers, now=None):
    now = now or datetime.now(timezone.utc)
    approval = json.loads(approval_bytes)
    plan = json.loads(plan_bytes)
    if (
        set(approval) != set(template(plan_bytes))
        or approval["schema_version"] != "2.0"
        or approval["test_only"] is not False
    ):
        raise ValueError("Incomplete signed approval")
    if approval["plan_sha256"] != hashlib.sha256(plan_bytes).hexdigest():
        raise ValueError("Approval binds another plan")
    if (
        not re.fullmatch(r"[A-Za-z0-9_.@+-]+", approval["approved_by"])
        or not approval["reason"].strip()
    ):
        raise ValueError("Missing trusted reviewer identity or rationale")
    begin = datetime.fromisoformat(approval["approved_at_utc"].replace("Z", "+00:00"))
    end = datetime.fromisoformat(approval["expires_at_utc"].replace("Z", "+00:00"))
    created = datetime.fromisoformat(plan["created_at_utc"].replace("Z", "+00:00"))
    if begin.tzinfo is None or end.tzinfo is None or not created <= begin <= now < end:
        raise ValueError("Approval not current")
    result = subprocess.run(
        [
            "ssh-keygen",
            "-Y",
            "verify",
            "-f",
            str(allowed_signers),
            "-I",
            approval["approved_by"],
            "-n",
            NAMESPACE,
            "-s",
            str(signature),
        ],
        input=approval_bytes,
        capture_output=True,
        timeout=10,
    )
    if result.returncode:
        raise ValueError("Reviewer signature rejected by trust configuration")
    return approval
