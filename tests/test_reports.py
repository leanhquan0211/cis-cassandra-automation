"""Current report/terminal regressions, without historical evaluator dependencies."""

from pathlib import Path
import io, json
import pytest
from pypdf import PdfReader
from pypdf.generic import ContentStream
from test_controls_v2 import cases, fixture_run
from cis_lab.commands import main
from cis_lab.presentation import print_terminal_report
from cis_lab.report import generate_html_report, generate_pdf_report, COLORS


def mixed_run(tmp_path, cases, monkeypatch):
    def mutate(nodes):
        nodes["cass-dev1"]["observations"]["4.1"]["data"]["levels"]["ROOT"] = "OFF"
        nodes["cass-dev2"]["observations"]["4.1"] = {"ok": False, "error": "SSH_FAILED"}

    _, out, rows = fixture_run(
        tmp_path, cases, monkeypatch, control="4.1,4.2", mutate=mutate
    )
    assert {r["status"] for r in rows} == {"PASS", "FAIL", "NEEDS_REVIEW", "ERROR"}
    return out, rows


def test_terminal_has_four_colored_states_and_keeps_manual_pending(
    tmp_path, cases, monkeypatch
):
    out, rows = mixed_run(tmp_path, cases, monkeypatch)
    stream = io.StringIO()
    print_terminal_report(rows, stream=stream, color="always")
    text = stream.getvalue()
    assert "NOT_IMPLEMENTED" not in text and "NOT_APPLICABLE" not in text
    assert all(
        code in text for code in ["\033[32m", "\033[31m", "\033[33m", "\033[35m"]
    )
    assert all(r["status"] == "NEEDS_REVIEW" for r in rows if r["control_id"] == "4.2")


def test_saved_terminal_view_does_not_modify_results_or_connect(
    tmp_path, cases, monkeypatch, capsys
):
    out, rows = mixed_run(tmp_path, cases, monkeypatch)
    path = out / "results.json"
    before = path.read_bytes()
    assert main(["report", "--input", str(path), "--terminal", "--color", "never"]) == 0
    assert path.read_bytes() == before
    assert "Kết quả đã lưu" in capsys.readouterr().out


def test_html_escapes_evidence_and_preserves_four_statuses(
    tmp_path, cases, monkeypatch
):
    out, rows = mixed_run(tmp_path, cases, monkeypatch)
    rows[0]["reason"] = "<script>not executable</script>"
    target = out / "checked.html"
    generate_html_report(rows, target)
    text = target.read_text(encoding="utf-8")
    assert "<script>not executable</script>" not in text
    assert "&lt;script&gt;" in text and "DỮ LIỆU KIỂM THỬ" in text
    assert all(color in text for color in COLORS.values())


def test_pdf_keeps_vietnamese_manual_results_and_actual_status_colors(
    tmp_path, cases, monkeypatch
):
    out, rows = mixed_run(tmp_path, cases, monkeypatch)
    target = out / "checked.pdf"
    generate_pdf_report(rows, target)
    reader = PdfReader(target)
    text = "\n".join(page.extract_text() for page in reader.pages)
    assert "NEEDS_REVIEW" in text and "Điều kiện kỹ thuật" in text
    drawn = []
    for page in reader.pages:
        for operands, operator in ContentStream(page.get_contents(), reader).operations:
            if operator == b"rg":
                drawn.append(tuple(float(value) for value in operands))
    for color in COLORS.values():
        code = color.lstrip("#")
        rgb = tuple(int(code[i : i + 2], 16) / 255 for i in (0, 2, 4))
        assert any(value == pytest.approx(rgb, abs=1e-5) for value in drawn)
