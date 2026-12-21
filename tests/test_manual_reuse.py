"""Confirmed fixture reviews may carry forward, never into live evidence."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path

import pytest
import yaml

from test_controls_v2 import cases, fixture_run
from cis_lab.commands import main
from cis_lab.review import submit_workspace
from cis_lab import review_reuse


# Chạy một lượt dữ liệu giả riêng, dùng chung đúng một file xác nhận trong test.
def run_fixture(
    tmp_path,
    cases,
    monkeypatch,
    name,
    *,
    control="4.2",
    mutate=None,
    confirm_manual=False,
):
    folder = tmp_path / name
    folder.mkdir()
    return fixture_run(
        folder,
        cases,
        monkeypatch,
        control=control,
        mutate=mutate,
        review_file=tmp_path / "manual-review.yml",
        confirm_manual=confirm_manual,
    )


# Soạn câu trả lời fixture, chưa xác nhận hay tạo quyết định cho lab.
def edit_fixture(tmp_path, *, indices=None, decision="PASS"):
    path = tmp_path / "manual-review.yml"
    form = yaml.safe_load(path.read_text(encoding="utf-8"))
    for i, item in enumerate(form["reviews"]):
        if indices is None or i in indices:
            item.update(
                decision=decision, reason="FIXTURE ONLY: inspected synthetic context"
            )
            item["answers"] = {key: decision == "PASS" for key in item["answers"]}
    path.write_text(yaml.safe_dump(form), encoding="utf-8")
    return path


# Xác nhận trong test chỉ dựa trên dữ liệu fixture, không tạo quyết định cho lab.
def confirm_fixture(tmp_path, *, indices=None, output_dir=None):
    path = edit_fixture(tmp_path, indices=indices)
    return submit_workspace(path, confirm=True, output_dir=output_dir)


# Một audit có cờ xác nhận thay được lệnh review riêng, vẫn thu bằng chứng mới.
def test_audit_confirms_saved_manual_and_collects_new_results(
    tmp_path, cases, monkeypatch
):
    _, first, _ = run_fixture(tmp_path, cases, monkeypatch, "first", control=None)
    before = (first / "results.json").read_bytes()
    edit_fixture(tmp_path)
    code, second, rows = run_fixture(
        tmp_path, cases, monkeypatch, "second", control=None, confirm_manual=True
    )
    assert (
        code == 0 and len(rows) == 50 and all(row["status"] == "PASS" for row in rows)
    )
    assert (first / "results.json").read_bytes() == before
    metadata = json.loads((second / "run.json").read_text(encoding="utf-8"))
    assert Path(metadata["manual_confirmation"]) == first / "final-results.json"
    assert (first / "manual-review-records.json").is_file()


# Duyệt một mục chỉ ảnh hưởng đúng mục đó, các mục bỏ trống vẫn chờ.
def test_combined_audit_accepts_partial_confirmation(tmp_path, cases, monkeypatch):
    run_fixture(tmp_path, cases, monkeypatch, "first")
    edit_fixture(tmp_path, indices={0})
    _, _, rows = run_fixture(
        tmp_path, cases, monkeypatch, "second", confirm_manual=True
    )
    assert [row["status"] for row in rows] == ["PASS", "NEEDS_REVIEW", "NEEDS_REVIEW"]


# Cờ có thể dùng từ audit đầu, không tạo xác nhận khi chưa có biểu mẫu.
def test_combined_audit_without_an_existing_form_only_collects(
    tmp_path, cases, monkeypatch
):
    _, first, rows = run_fixture(
        tmp_path, cases, monkeypatch, "first", confirm_manual=True
    )
    assert all(row["status"] == "NEEDS_REVIEW" for row in rows)
    assert not (first / "manual-review-records.json").exists()


# Không ghi thêm review hoặc gia hạn khi cờ được dùng với các mục kế thừa chưa sửa.
def test_combined_audit_does_not_reconfirm_unchanged_inherited_answers(
    tmp_path, cases, monkeypatch
):
    run_fixture(tmp_path, cases, monkeypatch, "first")
    edit_fixture(tmp_path)
    _, second, rows = run_fixture(
        tmp_path, cases, monkeypatch, "second", confirm_manual=True
    )
    prior = rows[0]["manual_review"]
    _, third, rows = run_fixture(
        tmp_path, cases, monkeypatch, "third", confirm_manual=True
    )
    assert rows[0]["manual_review"] == prior
    assert not (second / "manual-review-records.json").exists()
    assert json.loads((third / "run.json").read_text())["manual_confirmation"] is None


# Kết quả kỹ thuật mới luôn thắng xác nhận của bằng chứng cũ nếu vừa xuất hiện fault.
def test_combined_confirmation_cannot_hide_a_new_fault(tmp_path, cases, monkeypatch):
    run_fixture(tmp_path, cases, monkeypatch, "first")
    edit_fixture(tmp_path)

    # Fault chỉ trong fixture, không tắt cấu hình trên VM thật.
    def fault(nodes):
        nodes["cass-dev1"]["observations"]["4.2"]["data"]["enabled"] = False

    _, _, rows = run_fixture(
        tmp_path, cases, monkeypatch, "second", mutate=fault, confirm_manual=True
    )
    assert [row["status"] for row in rows] == ["FAIL", "PASS", "PASS"]
    _, _, rows = run_fixture(tmp_path, cases, monkeypatch, "third")
    assert rows[0]["status"] == "NEEDS_REVIEW"


# Tôn trọng cả quyết định không đạt của con người, không đổi nó thành PASS/NR.
def test_combined_audit_preserves_a_human_rejection(tmp_path, cases, monkeypatch):
    run_fixture(tmp_path, cases, monkeypatch, "first")
    edit_fixture(tmp_path, indices={0}, decision="FAIL")
    _, _, rows = run_fixture(
        tmp_path, cases, monkeypatch, "second", confirm_manual=True
    )
    assert rows[0]["technical_status"] == "PASS" and rows[0]["status"] == "FAIL"
    assert rows[0]["review_state"] == "rejected"
    _, _, again = run_fixture(tmp_path, cases, monkeypatch, "third")
    assert again[0]["status"] == "FAIL"


# Ghi chú người rà soát cũng được che bí mật trước khi lưu/cache/in terminal.
def test_combined_audit_redacts_manual_notes(tmp_path, cases, monkeypatch, capsys):
    _, first, _ = run_fixture(tmp_path, cases, monkeypatch, "first")
    path = edit_fixture(tmp_path, indices={0})
    form = yaml.safe_load(path.read_text(encoding="utf-8"))
    secret = "SYNTHETIC-DO-NOT-PRINT"
    form["reviews"][0]["reason"] = "FIXTURE checked password=" + secret
    path.write_text(yaml.safe_dump(form), encoding="utf-8")
    _, second, rows = run_fixture(
        tmp_path, cases, monkeypatch, "second", confirm_manual=True
    )
    assert rows[0]["status"] == "PASS" and "password=***" in rows[0]["reason"]
    for output in (
        first / "manual-review-records.json",
        second / "results.json",
        review_reuse.state_path(path),
    ):
        assert secret not in output.read_text(encoding="utf-8")
    assert secret not in capsys.readouterr().out


# Tạo CLI kiểm thử dùng dữ liệu cũ, không mở kết nối tới hệ thống thật.
def next_audit_args(tmp_path, audit):
    meta = json.loads((audit / "run.json").read_text(encoding="utf-8"))
    return [
        "audit",
        "--control",
        "4.2",
        "--inventory",
        meta["inventory"],
        "--policy",
        meta["policy_ref"],
        "--fixture",
        str(audit.parent / "facts.json"),
        "--out",
        str(tmp_path / "next-audit"),
        "--review-file",
        str(tmp_path / "manual-review.yml"),
        "--confirm-manual",
    ]


# Lỗi nhập hoặc chọn nhầm đầu vào phải giữ nguyên nháp và không công bố review dở.
@pytest.mark.parametrize("kind", ["answer", "context", "mode", "output", "hours"])
def test_combined_audit_rejects_bad_input_before_overwriting_form(
    tmp_path, cases, monkeypatch, capsys, kind
):
    _, first, _ = run_fixture(tmp_path, cases, monkeypatch, "first")
    path = edit_fixture(tmp_path)
    args = next_audit_args(tmp_path, first)
    if kind == "answer":
        form = yaml.safe_load(path.read_text(encoding="utf-8"))
        form["reviews"][0]["answers"]["enabled"] = None
        path.write_text(yaml.safe_dump(form), encoding="utf-8")
    elif kind == "context":
        changed = tmp_path / "different-policy.yml"
        changed.write_text("different: policy\n", encoding="utf-8")
        args += ["--policy", str(changed)]
    elif kind == "output":
        args += ["--out", str(first)]
    elif kind == "mode":
        index = args.index("--fixture")
        del args[index : index + 2]
    else:
        args += ["--valid-hours", "0"]
    before = path.read_bytes()
    assert main(args) == 2
    assert path.read_bytes() == before
    assert not (first / "final-results.json").exists()
    assert not (tmp_path / "next-audit/results.json").exists()
    message = capsys.readouterr().err
    assert "CIS-LAB:" in message
    if kind == "answer":
        assert "4.2/cass-dev1" in message and "true/false" in message


# Cùng bằng chứng được PASS ở run mới, vẫn dẫn người duyệt và thời điểm gốc.
def test_unchanged_review_is_reused_without_renewal(tmp_path, cases, monkeypatch):
    _, first, _ = run_fixture(tmp_path, cases, monkeypatch, "first")
    original = (first / "results.json").read_bytes()
    confirm_fixture(tmp_path, indices={0})
    _, _, rows = run_fixture(tmp_path, cases, monkeypatch, "second")
    assert [r["status"] for r in rows] == ["PASS", "NEEDS_REVIEW", "NEEDS_REVIEW"]
    prior = rows[0]["manual_review"]
    assert prior["origin_run_id"] != rows[0]["run_id"]
    _, _, again = run_fixture(tmp_path, cases, monkeypatch, "third")
    assert again[0]["manual_review"] == prior
    assert (first / "results.json").read_bytes() == original


# Điền PASS nhưng chưa --confirm không tạo xác nhận được dùng lại.
def test_unsent_answers_never_become_cached_pass(tmp_path, cases, monkeypatch):
    run_fixture(tmp_path, cases, monkeypatch, "first")
    path = tmp_path / "manual-review.yml"
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    value["reviews"][0]["decision"] = "PASS"
    path.write_text(yaml.safe_dump(value), encoding="utf-8")
    _, _, rows = run_fixture(tmp_path, cases, monkeypatch, "second")
    assert all(row["status"] == "NEEDS_REVIEW" for row in rows)


# Phát hiện fault hủy riêng mục đổi, bật lại vẫn phải duyệt mục đó một lần mới.
def test_fault_repair_requires_only_changed_subject_to_be_reviewed(
    tmp_path, cases, monkeypatch
):
    run_fixture(tmp_path, cases, monkeypatch, "first")
    confirm_fixture(tmp_path)

    # Tạo sai lệch trong dữ liệu giả của riêng node 1.
    def fault(nodes):
        nodes["cass-dev1"]["observations"]["4.2"]["data"]["enabled"] = False

    _, _, broken = run_fixture(tmp_path, cases, monkeypatch, "drift", mutate=fault)
    assert [r["status"] for r in broken] == ["FAIL", "PASS", "PASS"]
    _, after, repaired = run_fixture(tmp_path, cases, monkeypatch, "after")
    assert [r["status"] for r in repaired] == ["NEEDS_REVIEW", "PASS", "PASS"]
    result = confirm_fixture(tmp_path, indices={0})
    final = json.loads(result.read_text(encoding="utf-8"))
    assert all(row["status"] == "PASS" for row in final)
    archive = json.loads(
        (after / "manual-review-records.json").read_text(encoding="utf-8")
    )
    assert len(archive) == 1 and archive[0]["target"] == "cass-dev1"
    assert final[1]["manual_review"] == repaired[1]["manual_review"]


# Toàn bộ 16 mục kế thừa khi chỉ độ lệch giờ và thứ tự danh sách dao động.
def test_all_manual_reviews_survive_only_volatile_measurements(
    tmp_path, cases, monkeypatch
):
    run_fixture(tmp_path, cases, monkeypatch, "first", control=None)
    confirm_fixture(tmp_path)

    # Những thay đổi dưới đây không đổi yêu cầu đã được người kiểm thử duyệt.
    def noise(nodes):
        for item in nodes.values():
            item["observations"]["1.6"]["data"]["offset_ms"] = 12.34
            for cid in ("3.3", "3.7", "3.8"):
                item["observations"][cid]["data"]["roles"].reverse()
            item["observations"]["3.5"]["data"]["pid"] = 54321

    _, _, rows = run_fixture(
        tmp_path, cases, monkeypatch, "second", control=None, mutate=noise
    )
    assert len(rows) == 50 and all(row["status"] == "PASS" for row in rows)
    assert sum("manual_review" in row for row in rows) == 16


# Đổi một quyền vẫn được policy cho phép nhưng khác dữ liệu đã duyệt cũng cần review mới.
def test_same_technical_pass_and_role_count_do_not_hide_role_change(
    tmp_path, cases, monkeypatch
):
    run_fixture(tmp_path, cases, monkeypatch, "first", control="3.3")
    confirm_fixture(tmp_path)

    # Tắt LOGIN vẫn đạt kỹ thuật 3.3 nhưng đã thay đổi dữ liệu con người đã xem.
    def change(nodes):
        for item in nodes.values():
            item["observations"]["3.3"]["data"]["roles"][0]["can_login"] = False

    _, _, rows = run_fixture(
        tmp_path, cases, monkeypatch, "second", control="3.3", mutate=change
    )
    assert rows[0]["technical_status"] == "PASS"
    assert rows[0]["status"] == "NEEDS_REVIEW"


# Thay node, options audit hoặc lỗi thu thập đều làm mất xác nhận cũ.
@pytest.mark.parametrize("kind", ["machine", "options", "error"])
def test_changed_context_or_error_invalidates_review(
    tmp_path, cases, monkeypatch, kind
):
    run_fixture(tmp_path, cases, monkeypatch, "first")
    confirm_fixture(tmp_path)

    # Chỉ thay ngữ cảnh của node đầu tiên trong fixture.
    def change(nodes):
        first = nodes["cass-dev1"]
        if kind == "machine":
            first["metadata"]["machine_id"] = "ANOTHER-FIXTURE-NODE"
        elif kind == "options":
            first["observations"]["4.2"]["data"]["audit_options"] = {
                "enabled": True,
                "excluded_users": "new",
            }
        else:
            first["observations"]["4.2"] = {"ok": False, "error": "SYNTHETIC"}

    _, _, rows = run_fixture(tmp_path, cases, monkeypatch, "second", mutate=change)
    assert rows[0]["status"] == ("ERROR" if kind == "error" else "NEEDS_REVIEW")
    assert rows[1]["status"] == "PASS"


# Hết hạn 24 giờ không tự kéo dài chỉ vì trạng thái kỹ thuật vẫn tốt.
def test_expired_review_is_not_reused(tmp_path, cases, monkeypatch):
    run_fixture(tmp_path, cases, monkeypatch, "first")
    confirm_fixture(tmp_path)
    later = datetime.now(timezone.utc) + timedelta(hours=25)

    # Dịch đồng hồ của riêng phần cache, không thay ngày giờ hay dữ liệu VM nào.
    class Later(datetime):
        # Trả thời điểm giả để kiểm đường hết hiệu lực.
        @classmethod
        def now(cls, tz=None):
            return later

    monkeypatch.setattr(review_reuse, "datetime", Later)
    _, _, rows = run_fixture(tmp_path, cases, monkeypatch, "second")
    assert all(row["status"] == "NEEDS_REVIEW" for row in rows)


# Thu hồi rõ ràng chỉ ảnh hưởng lượt sau, không sửa kết quả đã công bố.
def test_review_reset_revokes_future_reuse(tmp_path, cases, monkeypatch):
    run_fixture(tmp_path, cases, monkeypatch, "first")
    final = confirm_fixture(tmp_path)
    before = final.read_bytes()
    assert main(["review-reset", "--file", str(tmp_path / "manual-review.yml")]) == 0
    _, _, rows = run_fixture(tmp_path, cases, monkeypatch, "second")
    assert all(row["status"] == "NEEDS_REVIEW" for row in rows)
    assert final.read_bytes() == before


# Người dùng có thể đưa một mục đang kế thừa về chờ review mà không ép các mục khác.
def test_human_can_revoke_one_inherited_subject(tmp_path, cases, monkeypatch):
    run_fixture(tmp_path, cases, monkeypatch, "first")
    confirm_fixture(tmp_path)
    run_fixture(tmp_path, cases, monkeypatch, "second")
    path = tmp_path / "manual-review.yml"
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    value["reviews"][0]["decision"] = "NEEDS_REVIEW"
    path.write_text(yaml.safe_dump(value), encoding="utf-8")
    final = submit_workspace(path, confirm=True)
    assert json.loads(final.read_text(encoding="utf-8"))[0]["status"] == "NEEDS_REVIEW"
    _, _, rows = run_fixture(tmp_path, cases, monkeypatch, "third")
    assert rows[0]["status"] == "NEEDS_REVIEW" and rows[1]["status"] == "PASS"


# Cache fixture không trở thành nguồn review live, cache live bị sửa không được chấp nhận.
def test_cache_authentication_and_source_isolation(tmp_path, monkeypatch):
    from cis_lab import provenance

    monkeypatch.setattr(provenance, "key", lambda create=False: b"x" * 32)
    path = tmp_path / "manual-review.yml"
    document = review_reuse._load(path, "ssh")
    document["entries"]["4.2@fixture"] = {"sentinel": "approved"}
    review_reuse._save(path, document)
    assert review_reuse._load(path, "ssh")["entries"]
    saved = json.loads(review_reuse.state_path(path).read_text(encoding="utf-8"))
    saved["entries"]["4.2@fixture"]["sentinel"] = "edited"
    review_reuse.state_path(path).write_text(json.dumps(saved), encoding="utf-8")
    assert not review_reuse._load(path, "ssh")["entries"]
    document["source_mode"] = "fixture"
    review_reuse._save(path, document)
    assert not review_reuse._load(path, "ssh")["entries"]


# Policy hoặc source đổi dù kỹ thuật vẫn đạt cũng phải hỏi người rà soát lại.
@pytest.mark.parametrize("kind", ["policy", "source", "archive"])
def test_changed_basis_or_missing_original_proof_is_not_reused(
    tmp_path, cases, monkeypatch, kind
):
    run_fixture(tmp_path, cases, monkeypatch, "first")
    final = confirm_fixture(tmp_path)
    next_cases = deepcopy(cases)
    if kind == "policy":
        next_cases[0]["approved_by"] = "ANOTHER FIXTURE APPROVER"
    elif kind == "source":
        import cis_lab.runner as runner

        original = runner.source_manifest()
        changed = dict(original, synthetic_source_revision="1" * 64)
        monkeypatch.setattr(runner, "source_manifest", lambda: changed)
    else:
        archive = final.parent / "manual-review-records.json"
        archive.write_text("[]", encoding="utf-8")
    _, _, rows = run_fixture(tmp_path, next_cases, monkeypatch, "second")
    assert all(row["status"] == "NEEDS_REVIEW" for row in rows)


# Không coi quyền DC không đổi chỉ vì network_authorizer vẫn bật.
def test_dc_grant_change_invalidates_manual_3_6(tmp_path, cases, monkeypatch):
    first_cases = deepcopy(cases)
    first_cases[1]["3.6"]["dc_permissions"] = [{"role": "fixture", "dcs": ["DC1"]}]
    run_fixture(tmp_path, first_cases, monkeypatch, "first", control="3.6")
    confirm_fixture(tmp_path)
    second_cases = deepcopy(first_cases)
    second_cases[1]["3.6"]["dc_permissions"][0]["dcs"] = ["DC2"]
    _, _, rows = run_fixture(
        tmp_path, second_cases, monkeypatch, "second", control="3.6"
    )
    assert rows[0]["technical_status"] == "PASS" and rows[0]["status"] == "NEEDS_REVIEW"


# Hai tiến trình trên controller không thể ghi cache cùng lúc rồi hồi sinh xác nhận cũ.
@pytest.mark.skipif(
    os.name == "nt", reason="Production controller uses Linux directory locks"
)
def test_state_updates_are_serialized_between_processes(tmp_path):
    import multiprocessing

    context = multiprocessing.get_context("fork")
    received, sent = context.Pipe(duplex=False)
    path = tmp_path / "manual-review.yml"

    # Tiến trình con chỉ báo khi thực sự vào được vùng khóa, không chạy audit live.
    def enter():
        with review_reuse._state_lock(path):
            sent.send("acquired")

    process = context.Process(target=enter, daemon=True)
    try:
        with review_reuse._state_lock(path):
            process.start()
            assert not received.poll(0.2)
        assert received.poll(3) and received.recv() == "acquired"
        process.join(3)
        assert process.exitcode == 0
    finally:
        if process.is_alive():
            process.terminate()
            process.join(3)
        received.close()
        sent.close()
