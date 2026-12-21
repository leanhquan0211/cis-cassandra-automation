"""Human decisions bind exact audit bytes, control, target and checklist."""

from copy import deepcopy
import getpass
import json
import os
from pathlib import Path
import tempfile
import uuid
import yaml
from config.render import load_mapping
from cis_lab.inputs import digest, write_json
from cis_lab.runner import utcnow
from cis_lab.registry import CONTROLS
from cis_lab.model import InputError
from cis_lab.redaction import redact
from cis_lab.validation import validate_results, validate_document


# Chọn một file làm việc cố định theo user, không dùng chung giữa thành viên.
def default_review_file():
    return os.environ.get(
        "CIS_MANUAL_REVIEW", str(Path.home() / ".config/cis-lab/manual-review.yml")
    )


# Kiểm tính toàn vẹn và nguồn của đúng lượt audit trước khi đọc hoặc duyệt.
def _audit_context(audit_dir):
    root = Path(audit_dir).resolve()
    rows = validate_results(
        json.loads((root / "results.json").read_text(encoding="utf-8"))
    )
    meta = json.loads((root / "run.json").read_text(encoding="utf-8"))
    if meta["results_sha256"] != digest(root / "results.json"):
        raise ValueError("Audit bytes changed")
    if {row["run_id"] for row in rows} != {meta["run_id"]}:
        raise ValueError("Mismatched audit context")
    if meta["source_mode"] == "ssh":
        from cis_lab.provenance import verify

        verify(root, meta)
    return root, rows, meta


# Đọc checklist máy có thể xử lý và bảo đảm đúng phiên bản đã audit.
def _checklist(control, meta):
    key = CONTROLS[control].package.replace(".", "/") + "/review.yml"
    path = Path(__file__).resolve().parents[1] / key
    if meta["source_hashes"].get(key) != digest(path):
        raise ValueError("Checklist changed since the audit. Use the audited source.")
    return path, load_mapping(path)["questions"]


# Chỉ cho ghi đè file biểu mẫu của công cụ, tránh đè nhầm đầu vào hoặc source.
def validate_review_file(path, *, forbidden=()):
    path = Path(path).expanduser().absolute()
    source = Path(__file__).resolve().parents[1]
    if path.is_symlink() or path.resolve().is_relative_to(source):
        raise ValueError("Manual workspace must be outside the source checkout")
    if path.resolve() in {
        Path(item).expanduser().resolve() for item in forbidden if item
    }:
        raise ValueError("Manual workspace cannot overwrite audit inputs")
    if path.suffix.lower() not in {".yml", ".yaml"}:
        raise ValueError("Manual workspace must be YAML")
    if path.exists() and load_mapping(path).get("format") != "cis-manual-review-v1":
        raise ValueError("Refusing to overwrite an unrelated file")
    return path


# Tạo biểu mẫu từ bằng chứng mới, giữ rõ xác nhận hợp lệ đã được kế thừa.
def _workspace_document(root, rows, meta):
    items = []
    for row in rows:
        if row["cis_status"] != "M":
            continue
        _, questions = _checklist(row["control_id"], meta)
        required = [question for question in questions if question.get("required")]
        prior = row.get("manual_review")
        items.append(
            {
                "control_id": row["control_id"],
                "target": row["target"],
                "technical_status": row["technical_status"],
                "technical_reason": row["technical_reason"],
                "actual": row["actual"],
                "expected": row["expected"],
                "evidence": row["evidence"],
                "checklist": {
                    question["id"]: question["question"] for question in required
                },
                "inherited_review": deepcopy(prior),
                "answers": deepcopy(prior["answers"])
                if prior
                else {question["id"]: None for question in required},
                "decision": prior.get("decision", row["status"])
                if prior
                else "NEEDS_REVIEW",
                "reason": prior["reason"] if prior else "",
            }
        )
    return {
        "format": "cis-manual-review-v1",
        "audit_dir": str(root),
        **{
            key: meta[key]
            for key in ("run_id", "results_sha256", "inventory_sha256", "policy_sha256")
        },
        "test_only": meta["source_mode"] != "ssh",
        "reviews": items,
    }


# Thay nguyên tử một file cố định, mục thay đổi mới phải được xác nhận lại.
def prepare_workspace(audit_dir, path):
    root, rows, meta = _audit_context(audit_dir)
    path = validate_review_file(path)
    document = _workspace_document(root, rows, meta)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".manual-review-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(
                "# File xác nhận Manual. Audit mới làm mới bằng chứng trong cùng file.\n"
                "# inherited_review ghi nguồn xác nhận đã kế thừa, không sửa trường này.\n"
                "# Chỉ sửa answers (true/false), decision và reason sau khi kiểm tra.\n"
                "# NEEDS_REVIEW = chưa duyệt. Không sửa các trường bằng chứng.\n"
            )
            yaml.safe_dump(document, stream, allow_unicode=True, sort_keys=False)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return path


# Ghi xác nhận thực tế gắn đúng run, target và checklist hash.
def record_review(
    audit_dir,
    control,
    target,
    decision,
    reason,
    *,
    reviewer=None,
    confirm=False,
    answers=None,
):
    root, rows, meta = _audit_context(audit_dir)
    record = _review_record(
        rows,
        meta,
        control,
        target,
        decision,
        reason,
        reviewer=reviewer,
        confirm=confirm,
        answers=answers,
    )
    path = root / "reviews" / ("review-" + uuid.uuid4().hex + ".json")
    write_json(path, record)
    return path


# Kiểm một quyết định của người rà soát, chưa ghi bất kỳ hồ sơ nào.
def _review_record(
    rows,
    meta,
    control,
    target,
    decision,
    reason,
    *,
    reviewer=None,
    confirm=False,
    answers=None,
):
    if control not in CONTROLS or CONTROLS[control].assessment != "M":
        raise ValueError("Only Manual controls can be reviewed")
    selected = [r for r in rows if r["control_id"] == control and r["target"] == target]
    if (
        len(selected) != 1
        or decision not in {"PASS", "FAIL"}
        or not isinstance(reason, str)
        or not reason.strip()
    ):
        raise ValueError("Invalid review subject/decision")
    row = selected[0]
    if row["technical_status"] == "ERROR":
        raise ValueError(
            "Collection ERROR must be resolved by a new audit, not a Manual decision"
        )
    if decision == "PASS" and row["technical_status"] != "PASS":
        raise ValueError(
            "Cannot override technical FAIL, ERROR or missing evidence with PASS"
        )
    if not confirm:
        raise ValueError("Reviewer must explicitly confirm the decision")
    checklist, questions = _checklist(control, meta)
    required = set()
    for q in questions:
        if q.get("required"):
            required.add(q["id"])
    if answers is None:
        answers = {}
    else:
        answers = answers
    if set(answers) != required or any(
        type(value) is not bool for value in answers.values()
    ):
        raise ValueError("Answer every checklist question explicitly")
    if decision == "PASS" and not all(answers.values()):
        raise ValueError("Manual PASS requires every required answer to be true")
    record = {
        "schema_version": "2.0",
        "run_id": meta["run_id"],
        "results_sha256": meta["results_sha256"],
        "inventory_sha256": meta["inventory_sha256"],
        "policy_sha256": meta["policy_sha256"],
        "control_id": control,
        "target": target,
        "decision": decision,
        "reason": redact(reason.strip()),
        "reviewer": reviewer or getpass.getuser(),
        "operator": getpass.getuser(),
        "reviewed_at": utcnow(),
        "checklist_sha256": digest(checklist),
        "answers": answers,
        "test_only": meta["source_mode"] != "ssh",
        "identity_verification": "Operator assertion, not a cryptographic reviewer signature",
    }
    validate_document(record, "review-v2")
    return record


# Đọc một biểu mẫu chung, kiểm mọi mục trước khi xuất kết quả có xác nhận.
def submit_workspace(
    path,
    *,
    confirm=False,
    output_dir=None,
    valid_hours=24,
    only_if_changed=False,
    expected_context=None,
):
    if not confirm:
        raise ValueError("Reviewer must explicitly confirm the decision")
    if type(valid_hours) is not int or not 1 <= valid_hours <= 168:
        raise ValueError("Manual validity must be 1 to 168 hours")
    document = load_mapping(Path(path).expanduser())
    root, rows, meta = _audit_context(document["audit_dir"])
    if expected_context and any(
        meta.get(key) != value for key, value in expected_context.items()
    ):
        raise InputError(
            "File Manual thuộc mã nguồn, inventory/policy hoặc chế độ thu thập khác. "
            "Nếu vừa nâng mã nguồn, chạy audit mới không có --confirm-manual rồi điền biểu mẫu mới. "
            "Biểu mẫu hiện tại chưa bị ghi đè."
        )
    expected = _workspace_document(root, rows, meta)
    if set(document) != set(expected):
        raise InputError(
            "Cấu trúc file Manual bị đổi. Chỉ sửa answers, decision và reason."
        )
    for key in expected.keys() - {"reviews"}:
        if (
            type(document[key]) is not type(expected[key])
            or document[key] != expected[key]
        ):
            raise InputError(
                "Ngữ cảnh đầu file Manual đã bị đổi. Giữ nguyên run, đường dẫn audit và các hash."
            )
    items = document["reviews"]
    originals = expected["reviews"]
    if not isinstance(items, list) or len(items) != len(originals):
        raise ValueError("Do not remove or add Manual subjects")
    subjects = {(item["control_id"], item["target"]): item for item in originals}
    seen = set()
    records = []
    pending_subjects = set()
    revoked = []
    changed = False
    for item in items:
        if not isinstance(item, dict) or set(item) != set(originals[0]):
            raise ValueError("Invalid Manual subject fields")
        key = (item["control_id"], item["target"])
        if key not in subjects or key in seen:
            raise ValueError("Unknown or duplicate Manual subject")
        seen.add(key)
        original = subjects[key]
        changed = changed or any(
            item[field] != original[field]
            for field in ("answers", "decision", "reason")
        )
        for field in original.keys() - {"answers", "decision", "reason"}:
            if item[field] != original[field]:
                raise InputError(
                    f"Manual {key[0]}/{key[1]}: trường chỉ đọc đã bị sửa. "
                    "Chỉ sửa answers, decision và reason. Biểu mẫu chưa bị ghi đè."
                )
        if item["decision"] == "NEEDS_REVIEW":
            pending_subjects.add(key)
            revoked.append(key[0] + "@" + key[1])
            continue
        if original["inherited_review"] and all(
            item[field] == original[field]
            for field in ("answers", "decision", "reason")
        ):
            # Giữ nguồn và hạn cũ, không mạo nhận một lần duyệt mới.
            continue
        try:
            record = _review_record(
                rows,
                meta,
                *key,
                item["decision"],
                item["reason"],
                confirm=True,
                answers=item["answers"],
            )
        except ValueError as error:
            messages = {
                "Answer every checklist question explicitly": "Trả lời đủ các câu trong answers bằng true/false, không để null hoặc chuỗi trong dấu nháy.",
                "Manual PASS requires every required answer to be true": "PASS yêu cầu mọi câu bắt buộc đều là true.",
                "Invalid review subject/decision": "decision phải là PASS/FAIL và reason phải có nhận xét thực tế.",
                "Cannot override technical FAIL, ERROR or missing evidence with PASS": "Kỹ thuật chưa PASS, không thể xác nhận PASS.",
                "Collection ERROR must be resolved by a new audit, not a Manual decision": "Cần xử lý lỗi thu thập và audit lại, không dùng Manual để đổi ERROR.",
            }
            message = messages.get(
                str(error),
                "Xác nhận chưa hợp lệ. Kiểm tra checklist và ngữ cảnh audit gốc.",
            )
            raise InputError(
                f"Manual {key[0]}/{key[1]}: {message} Biểu mẫu chưa bị ghi đè."
            ) from error
        records.append(record)
    if only_if_changed and not changed:
        return None
    if output_dir:
        destination = Path(output_dir)
    elif (root / "final-results.json").exists() or (
        root / "final-report.html"
    ).exists():
        destination = root / ("manual-final-" + uuid.uuid4().hex[:12])
    else:
        destination = root
    if (destination / "manual-review-records.json").exists():
        raise InputError(
            "--out đã có kết quả Manual. Bỏ --out để tự chọn nơi lưu mới, giữ báo cáo cũ."
        )
    target = finalize(
        root, destination, review_records=records, pending_subjects=pending_subjects
    )
    archive = destination / "manual-review-records.json"
    write_json(archive, records)
    from cis_lab.review_reuse import remember

    remember(path, meta, records, archive, valid_hours, revoked)
    return target


# Tổng hợp review sang kết quả mới mà không ghi đè audit gốc.
def finalize(audit_dir, output_dir=None, *, review_records=None, pending_subjects=()):
    root, rows, meta = _audit_context(audit_dir)
    if output_dir:
        destination = Path(output_dir)
    else:
        destination = root
    if (destination / "final-results.json").exists() or (
        destination / "final-report.html"
    ).exists():
        raise ValueError(
            "Final results already exist. Keep the published immutable result."
        )
    subjects = {(r["control_id"], r["target"]) for r in rows if r["cis_status"] == "M"}
    decisions = {}
    if review_records is None:
        review_records = [
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted((root / "reviews").glob("*.json"))
        ]
    for value in review_records:
        record = validate_document(value, "review-v2")
        if any(
            record[k] != meta[k]
            for k in ("run_id", "results_sha256", "policy_sha256", "inventory_sha256")
        ):
            raise ValueError("Review belongs to another audit or input set")
        c = CONTROLS[record["control_id"]]
        checklist = (
            Path(__file__).resolve().parents[1]
            / c.package.replace(".", "/")
            / "review.yml"
        )
        if meta["source_hashes"].get(
            c.package.replace(".", "/") + "/review.yml"
        ) != digest(checklist):
            raise ValueError("Checklist changed since the audit")
        if digest(checklist) != record["checklist_sha256"] or (
            meta["source_mode"] == "ssh" and record["test_only"]
        ):
            raise ValueError("Review is not valid for this live checklist")
        from config.render import load_mapping

        required = set()
        for q in load_mapping(checklist)["questions"]:
            if q.get("required"):
                required.add(q["id"])
        if set(record.get("answers", {})) != required or any(
            type(v) is not bool for v in record["answers"].values()
        ):
            raise ValueError("Incomplete review checklist")
        if record["decision"] == "PASS" and not all(record["answers"].values()):
            raise ValueError("Checklist does not support PASS")
        key = (record["control_id"], record["target"])
        if key not in subjects:
            raise ValueError("Review target is not part of the audited Manual scope")
        if key in decisions:
            raise ValueError("Conflicting reviews require explicit resolution")
        decisions[key] = record
    result = deepcopy(rows)
    for row in result:
        subject = (row["control_id"], row["target"])
        if subject in pending_subjects and row.get("manual_review"):
            row.update(
                status="NEEDS_REVIEW",
                review_state="pending",
                reason="Người vận hành yêu cầu rà soát Manual lại",
            )
            row.pop("manual_review", None)
            row.pop("reviewer", None)
        record = decisions.get(subject)
        if record:
            if row["cis_status"] != "M" or record["decision"] not in {"PASS", "FAIL"}:
                raise ValueError("Invalid manual decision")
            if row["technical_status"] == "ERROR":
                raise ValueError("Collection ERROR cannot become a compliance decision")
            if record["decision"] == "PASS" and row["technical_status"] != "PASS":
                raise ValueError("Technical state cannot be overridden")
            row.update(
                status=record["decision"],
                review_state="approved" if record["decision"] == "PASS" else "rejected",
                reason="Rà soát Manual: " + record["reason"],
                reviewer=record["reviewer"],
            )
            row.pop("manual_review", None)
    result = redact(result)
    validate_results(result)
    target = destination / "final-results.json"
    write_json(target, result)
    from cis_lab.report import generate_html_report

    generate_html_report(result, destination / "final-report.html")
    return target
