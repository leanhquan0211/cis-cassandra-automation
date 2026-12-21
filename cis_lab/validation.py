"""Validate new results and read historical v1 results without rewriting them."""

import copy
import json
import math
from pathlib import Path
from datetime import datetime, timezone
from jsonschema import Draft7Validator, FormatChecker
from cis_lab.registry import CONTROLS

ROOT = Path(__file__).resolve().parents[1]


# Kiểm JSON theo schema hiện hành của tài liệu.
def validate_document(value, name):
    if name not in {"plan-v2", "review-v2"}:
        raise ValueError("Unknown contract")
    schema = json.loads(
        (ROOT / "schemas" / (name + ".json")).read_text(encoding="utf-8")
    )
    Draft7Validator(schema, format_checker=FormatChecker()).validate(value)
    return value


# Kiểm contract kết quả mới hoặc đọc rõ schema lịch sử.
def validate_results(rows, schema_path=None):
    if not isinstance(rows, list):
        raise ValueError("Expected results array")
    versions = set()
    for r in rows:
        if isinstance(r, dict):
            versions.add(r.get("schema_version"))
    if len(versions) > 1 or versions - {"1.0", "2.0"}:
        raise ValueError("Mixed or unsupported results versions")
    if schema_path:
        schema_file = Path(schema_path)
    else:
        schema_file = (
            ROOT
            / "schemas"
            / ("results-v1.json" if versions == {"1.0"} else "results.json")
        )
    schema = json.loads(schema_file.read_text(encoding="utf-8"))
    validator = Draft7Validator(schema, format_checker=FormatChecker())
    seen = set()
    run_ids = set()
    for row in rows:
        validator.validate(row)
        control = CONTROLS[row["control_id"]]
        if (row["owner"], row["cis_status"], row["scope"]) != (
            control.owner,
            control.assessment,
            control.scope,
        ):
            raise ValueError("Control metadata mismatch")
        key = (row["control_id"], row["target"])
        if key in seen:
            raise ValueError("Duplicate control/target")
        seen.add(key)
        run_ids.add(row["run_id"])
        stamp = datetime.fromisoformat(row["timestamp_utc"].replace("Z", "+00:00"))
        if stamp.utcoffset() != timezone.utc.utcoffset(None):
            raise ValueError("Expected UTC timestamp")
        if not math.isfinite(row["duration_ms"]):
            raise ValueError("Non-finite duration")
        if row["schema_version"] == "2.0":
            technical = row["technical_status"]
            state = row["review_state"]
            status = row["status"]
            if row["cis_status"] == "A":
                if state != "not_required" or status != technical:
                    raise ValueError(
                        "Automated result must preserve its technical verdict"
                    )
            elif state == "approved":
                if technical != "PASS" or status != "PASS":
                    raise ValueError(
                        "Manual PASS requires a technical PASS and bound human review"
                    )
            elif state == "rejected":
                if technical == "ERROR" or status != "FAIL":
                    raise ValueError(
                        "Manual rejection cannot conceal a collection error"
                    )
            elif state == "pending":
                if technical != "PASS" or status != "NEEDS_REVIEW":
                    raise ValueError("Manual technical PASS must wait for review")
            elif state != "required" or technical == "PASS" or status != technical:
                raise ValueError("Invalid Manual result/review state")
            if "manual_review" in row:
                inherited = row["manual_review"]
                if (
                    row["cis_status"] != "M"
                    or technical != "PASS"
                    or status not in {"PASS", "FAIL"}
                    or state != ("approved" if status == "PASS" else "rejected")
                    or inherited.get("kind") != "inherited"
                    or inherited.get("decision", status) != status
                    or not inherited.get("origin_run_id")
                    or inherited.get("reviewer") != row.get("reviewer")
                    or not inherited.get("answers")
                    or not all(
                        type(value) is bool for value in inherited["answers"].values()
                    )
                    or (status == "PASS" and not all(inherited["answers"].values()))
                    or not inherited.get("fingerprint")
                ):
                    raise ValueError("Invalid inherited Manual review")
                reviewed = datetime.fromisoformat(
                    inherited["reviewed_at"].replace("Z", "+00:00")
                )
                expires = datetime.fromisoformat(
                    inherited["valid_until"].replace("Z", "+00:00")
                )
                if (
                    reviewed.tzinfo is None
                    or expires.tzinfo is None
                    or not reviewed <= stamp < expires
                ):
                    raise ValueError(
                        "Inherited Manual review was not valid at collection"
                    )
    if len(run_ids) > 1:
        raise ValueError("One run per result set")
    return copy.deepcopy(rows)
