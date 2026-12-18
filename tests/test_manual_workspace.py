"""Reusable Manual form, exact audit binding and concise plan presentation."""

from copy import deepcopy
import io
import json
import os
from pathlib import Path

import pytest
import yaml

from test_controls_v2 import cases, fixture_run
from cis_lab.commands import main
from cis_lab.inputs import digest
from cis_lab.planning import build_plan
from cis_lab.presentation import print_plan_summary
from cis_lab.review import prepare_workspace, submit_workspace, validate_review_file


# Đọc một biểu mẫu YAML do audit tạo trong thư mục kiểm thử.
def read_form(tmp_path):
    return yaml.safe_load((tmp_path / "manual-review.yml").read_text(encoding="utf-8"))


# Mô phỏng xác nhận của người kiểm thử, không tạo review cho bất kỳ VM thật.
def answer(item, decision="PASS"):
    item["decision"] = decision
    item["reason"] = "FIXTURE ONLY: checked synthetic evidence"
    item["answers"] = {key: decision == "PASS" for key in item["answers"]}


# Lưu thay đổi của người kiểm thử lên chính file biểu mẫu đang có.
def save_form(tmp_path, form):
    path = tmp_path / "manual-review.yml"
    path.write_text(yaml.safe_dump(form, allow_unicode=True), encoding="utf-8")
    return path


# Audit mới phải thay cùng file và bỏ mọi xác nhận của lượt cũ.
def test_next_audit_reuses_one_private_file_and_resets_decisions(
    tmp_path, cases, monkeypatch
):
    first = tmp_path / "first"
    first.mkdir()
    _, audit, _ = fixture_run(first, cases, monkeypatch, control="4.2")
    path = tmp_path / "manual-review.yml"
    prepare_workspace(audit, path)
    form = read_form(tmp_path)
    assert len(form["reviews"]) == 3 and form["test_only"] is True
    answer(form["reviews"][0])
    save_form(tmp_path, form)
    second = tmp_path / "second"
    second.mkdir()
    _, audit2, _ = fixture_run(second, cases, monkeypatch, control="4.2")
    prepare_workspace(audit2, path)
    new = read_form(tmp_path)
    assert new["run_id"] != form["run_id"]
    assert all(item["decision"] == "NEEDS_REVIEW" for item in new["reviews"])
    assert all(
        value is None for item in new["reviews"] for value in item["answers"].values()
    )
    assert not list(tmp_path.glob(".manual-review-*"))
    if os.name != "nt":
        assert path.stat().st_mode & 0o077 == 0


# Chỉ mục đã xác nhận được PASS, bằng chứng gốc không đổi và không cần SSH.
def test_partial_review_has_final_report_and_one_archived_batch(
    tmp_path, cases, monkeypatch
):
    _, audit, _ = fixture_run(tmp_path, cases, monkeypatch, control="4.2")
    before = (audit / "results.json").read_bytes()
    form = read_form(tmp_path)
    answer(form["reviews"][0])
    path = save_form(tmp_path, form)
    result = submit_workspace(path, confirm=True)
    final = json.loads(result.read_text(encoding="utf-8"))
    assert [row["status"] for row in final].count("PASS") == 1
    assert [row["status"] for row in final].count("NEEDS_REVIEW") == 2
    records = json.loads(
        (audit / "manual-review-records.json").read_text(encoding="utf-8")
    )
    assert len(records) == 1 and records[0]["test_only"] is True
    assert (audit / "results.json").read_bytes() == before
    assert (audit / "final-report.html").is_file()
    # Duyệt bổ sung giữ kết quả đã công bố, không ghi đè file cũ.
    answer(form["reviews"][1])
    save_form(tmp_path, form)
    new_result = submit_workspace(path, confirm=True)
    assert new_result != result
    assert json.loads(result.read_text(encoding="utf-8")) == final


# CLI nhận cả bảng Manual qua một lệnh và vẫn giữ trạng thái kỹ thuật.
def test_review_manual_cli_accepts_pass_and_fail(tmp_path, cases, monkeypatch, capsys):
    _, audit, _ = fixture_run(tmp_path, cases, monkeypatch, control="4.2")
    form = read_form(tmp_path)
    answer(form["reviews"][0], "FAIL")
    answer(form["reviews"][1])
    path = save_form(tmp_path, form)
    assert (
        main(["review-manual", "--file", str(path), "--confirm", "--color", "never"])
        == 1
    )
    final = json.loads((audit / "final-results.json").read_text(encoding="utf-8"))
    assert {row["status"] for row in final} == {"PASS", "FAIL", "NEEDS_REVIEW"}
    assert all(row["technical_status"] == "PASS" for row in final)
    assert "Kết quả đã lưu" in capsys.readouterr().out


# Cả tám mã Manual và đủ phạm vi node/cụm dùng chung một biểu mẫu.
def test_all_sixteen_manual_rows_share_one_form(tmp_path, cases, monkeypatch):
    _, audit, _ = fixture_run(tmp_path, cases, monkeypatch)
    form = read_form(tmp_path)
    assert len(form["reviews"]) == 16
    assert len({item["control_id"] for item in form["reviews"]}) == 8
    for item in form["reviews"]:
        answer(item)
    result = submit_workspace(save_form(tmp_path, form), confirm=True)
    final = json.loads(result.read_text(encoding="utf-8"))
    assert len(final) == 50 and all(row["status"] == "PASS" for row in final)
    assert all("FIXTURE" in row["evidence"] for row in final)
    records = json.loads(
        (audit / "manual-review-records.json").read_text(encoding="utf-8")
    )
    assert len(records) == 16 and all(record["test_only"] for record in records)


# Không chấp nhận thay metadata, bằng chứng, câu trả lời hoặc phạm vi để lấy PASS.
@pytest.mark.parametrize(
    "tamper",
    [
        "run",
        "policy",
        "evidence",
        "duplicate",
        "missing",
        "false",
        "string",
        "reason",
        "confirm",
    ],
)
def test_invalid_manual_batch_writes_no_partial_result(
    tmp_path, cases, monkeypatch, tamper
):
    _, audit, _ = fixture_run(tmp_path, cases, monkeypatch, control="4.2")
    form = read_form(tmp_path)
    for item in form["reviews"]:
        answer(item)
    if tamper == "run":
        form["run_id"] = "run-another"
    elif tamper == "policy":
        form["policy_sha256"] = "0" * 64
    elif tamper == "evidence":
        form["reviews"][-1]["actual"] = "edited"
    elif tamper == "duplicate":
        form["reviews"][-1] = deepcopy(form["reviews"][0])
    elif tamper == "missing":
        form["reviews"][-1]["answers"] = {}
    elif tamper == "false":
        form["reviews"][-1]["answers"]["context"] = False
    elif tamper == "string":
        form["reviews"][-1]["answers"]["context"] = "true"
    elif tamper == "reason":
        form["reviews"][-1]["reason"] = ""
    path = save_form(tmp_path, form)
    with pytest.raises(ValueError):
        submit_workspace(path, confirm=tamper != "confirm")
    assert not (audit / "final-results.json").exists()
    assert not (audit / "manual-review-records.json").exists()
    assert not (audit / "reviews").exists()


# Con người không được chuyển kết quả kỹ thuật FAIL/ERROR/thiếu policy sang PASS.
@pytest.mark.parametrize("state", ["FAIL", "ERROR", "NEEDS_REVIEW"])
def test_manual_batch_cannot_override_technical_state(
    tmp_path, cases, monkeypatch, state
):
    def mutate(nodes):
        if state == "FAIL":
            nodes["cass-dev1"]["observations"]["4.2"]["data"]["enabled"] = False
        elif state == "ERROR":
            nodes["cass-dev1"]["observations"]["4.2"] = {
                "ok": False,
                "error": "SSH_FAILED",
            }

    control = "4.2"
    if state == "NEEDS_REVIEW":
        cases[0]["platform"].pop("dedicated_user")
        control = "1.1"
    _, audit, _ = fixture_run(
        tmp_path, cases, monkeypatch, control=control, mutate=mutate
    )
    form = read_form(tmp_path)
    assert form["reviews"][0]["technical_status"] == state
    answer(form["reviews"][0])
    with pytest.raises(ValueError):
        submit_workspace(save_form(tmp_path, form), confirm=True)
    assert not (audit / "final-results.json").exists()


# File mặc định theo môi trường và audit không có M phải xóa yêu cầu cũ.
def test_default_path_and_no_manual_run(tmp_path, cases, monkeypatch):
    monkeypatch.setenv("CIS_MANUAL_REVIEW", str(tmp_path / "manual-review.yml"))
    from cis_lab.review import default_review_file

    assert default_review_file() == str(tmp_path / "manual-review.yml")
    _, _, _ = fixture_run(tmp_path, cases, monkeypatch, control="4.1")
    assert read_form(tmp_path)["reviews"] == []
    assert main(["review-manual", "--confirm", "--color", "never"]) == 0


# Biểu mẫu không được ghi đè cấu hình/source hoặc trỏ qua symlink.
def test_review_workspace_rejects_unrelated_input_and_source(tmp_path):
    file = tmp_path / "policy.yml"
    file.write_text("policy: do-not-change\n", encoding="utf-8")
    with pytest.raises(ValueError):
        validate_review_file(file)
    assert file.read_text(encoding="utf-8") == "policy: do-not-change\n"
    with pytest.raises(ValueError):
        validate_review_file(Path(__file__).parents[1] / "controls/cis_4_2/review.yml")
    with pytest.raises(ValueError):
        validate_review_file(
            tmp_path / "answers.yml", forbidden=[tmp_path / "answers.yml"]
        )
    if os.name != "nt":
        linked = tmp_path / "linked.yml"
        linked.symlink_to(file)
        with pytest.raises(ValueError):
            validate_review_file(linked)


# Tóm tắt không in snapshot/hash nội bộ nhưng hồ sơ plan vẫn đầy đủ.
def test_concise_plan_and_explicit_details(tmp_path, cases, monkeypatch, capsys):
    _, audit, _ = fixture_run(tmp_path, cases, monkeypatch, control="4.1")
    path = tmp_path / "fault-plan.json"
    plan = build_plan(audit, path, kind="fault", controls="4.1", targets="cass-dev1")
    plan["expected"] = {
        "cass-dev1": {
            "protected": {"sha256": "HASH_SENTINEL", "xattrs": "ACL_SENTINEL"}
        }
    }
    path.write_text(json.dumps(plan), encoding="utf-8")
    before = digest(path)
    capsys.readouterr()
    assert main(["show-plan", "--plan", str(path)]) == 0
    text = capsys.readouterr().out
    assert "ROOT logging OFF" in text
    assert "HASH_SENTINEL" not in text and "ACL_SENTINEL" not in text
    assert len(text.splitlines()) < 16
    assert main(["show-plan", "--plan", str(path), "--details"]) == 0
    assert "HASH_SENTINEL" in capsys.readouterr().out
    assert digest(path) == before


# Thao tác CQL phải nêu rõ role/resource bị tác động trước khi phê duyệt.
def test_summary_shows_cql_changes_not_protected_snapshots():
    stream = io.StringIO()
    print_plan_summary(
        {
            "kind": "remediation",
            "engine": "general",
            "test_only": True,
            "expires_at_utc": "2099-01-01T00:00:00Z",
            "blocked": [],
            "skipped": [],
            "actions": [
                {
                    "control_id": "3.3",
                    "target": "cass-dev1",
                    "signed_approval_required": True,
                    "parameters": {
                        "operations": [{"operation": "drop", "role": "cis_fault_test"}]
                    },
                }
            ],
        },
        "example.json",
        stream=stream,
    )
    assert "operation=drop | role=cis_fault_test" in stream.getvalue()
