"""Output contracts: readable statuses, safe text, colors and JSON compatibility."""
import copy
import io
import json
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from checks.access.common import STATUSES, result
from cis_lab import cli
from cis_lab.presentation import STATUS_STYLES, print_terminal_report
from cis_lab.report import generate_html_report, generate_pdf_report

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def rows():
    controls = ("1.1", "2.1", "3.3", "3.5", "4.1", "5.1")
    return [result(cid, "test-node", status, {}, {}, "FIXTURE status preview", run_id="test-colors",
                   policy_ref="fixture-policy", evidence="FIXTURE synthetic output test")
            for cid, status in zip(controls, STATUSES)]


def test_terminal_outputs_every_record_and_preserves_results(rows):
    original = copy.deepcopy(rows)
    stream = io.StringIO()
    print_terminal_report(rows, stream=stream, color="always")
    text = stream.getvalue()
    assert "FIXTURE" in text and "6 bản ghi / 6 mã" in text
    for row in rows:
        assert row["control_id"] in text
        assert "\033[" + STATUS_STYLES[row["status"]]["ansi"] + "m" in text
    assert rows == original


@pytest.mark.parametrize("mode,no_color,term,tty,expected", [
    ("auto", False, "xterm", True, True),
    ("auto", True, "xterm", True, False),
    ("auto", False, "dumb", True, False),
    ("auto", False, "xterm", False, False),
    ("never", False, "xterm", True, False),
    ("always", True, "dumb", False, True),
])
def test_color_modes_do_not_pollute_redirected_output(rows, monkeypatch, mode, no_color, term, tty, expected):
    class Stream(io.StringIO):
        def isatty(self):
            return tty
    monkeypatch.setenv("TERM", term)
    monkeypatch.delenv("NO_COLOR", raising=False)
    if no_color:
        monkeypatch.setenv("NO_COLOR", "")
    stream = Stream()
    print_terminal_report(rows, stream=stream, color=mode)
    assert ("\033[" in stream.getvalue()) is expected


def test_terminal_redacts_secrets_and_removes_injected_control_sequences(rows):
    rows[0]["reason"] = "password=PRIVATE_SENTINEL\n\033[31mspoof"
    rows[0]["target"] = "node\n\033[32mspoof"
    stream = io.StringIO()
    print_terminal_report(rows, stream=stream, color="never")
    text = stream.getvalue()
    assert "PRIVATE_SENTINEL" not in text
    assert "\033" not in text
    assert "node\n" not in text


def test_html_colors_labels_and_filters_keep_result_semantics(rows, tmp_path):
    rows[0]["target"] = '<img src=x onerror="alert(1)">'
    original = copy.deepcopy(rows)
    output = tmp_path / "report.html"
    generate_html_report(rows, output)
    text = output.read_text()
    for status in STATUSES:
        assert 'class="status status-' + status + '"' in text
        assert STATUS_STYLES[status]["fg"] in text
        assert STATUS_STYLES[status]["bg"] in text
    assert 'data-status="ERROR"' in text
    assert "<img src=x" not in text
    assert rows == original


def test_pdf_has_status_text_and_real_color_operators(rows, tmp_path):
    from pypdf import PdfReader
    from pypdf.generic import ContentStream
    output = tmp_path / "report.pdf"
    generate_pdf_report(rows, output)
    reader = PdfReader(output)
    text = "\n".join(page.extract_text() for page in reader.pages)
    drawn_colors = []
    for page in reader.pages:
        stream = ContentStream(page.get_contents(), reader)
        drawn_colors += [tuple(float(v) for v in operands) for operands, operator in stream.operations if operator == b"rg"]
    for status in STATUSES:
        assert status in text
        code = STATUS_STYLES[status]["fg"].lstrip("#")
        expected = tuple(int(code[i:i + 2], 16) / 255 for i in (0, 2, 4))
        assert any(color == pytest.approx(expected, abs=1e-5) for color in drawn_colors)


def test_saved_terminal_report_is_read_only_and_never_connects(rows, tmp_path, capsys):
    source = tmp_path / "results.json"
    source.write_text(json.dumps(rows))
    before = source.read_bytes()
    with patch("subprocess.run", side_effect=AssertionError("No live collector")), \
            patch("socket.socket", side_effect=AssertionError("No live network")):
        assert cli.main(["report", "--input", str(source), "--terminal", "--color", "never"]) == 0
    assert "ERROR=1" in capsys.readouterr().out
    assert source.read_bytes() == before
    assert list(tmp_path.iterdir()) == [source]


@pytest.mark.parametrize("output_format", [None, "table", "json"])
def test_audit_terminal_and_json_formats(full_policy, full_fixture, tmp_path, capsys, output_format):
    policy = tmp_path / "policy.yml"
    fixture = tmp_path / "facts.json"
    policy.write_text(yaml.safe_dump(full_policy))
    fixture.write_text(json.dumps(full_fixture))
    arguments = ["audit", "--inventory", str(ROOT / "inventories/dev.yml"),
                 "--policy", str(policy), "--fixture", str(fixture),
                 "--out", str(tmp_path / "run"), "--color", "always"]
    if output_format is not None:
        arguments += ["--format", output_format]
    with patch("subprocess.run", side_effect=AssertionError("Fixture must stay offline")):
        code = cli.main(arguments)
    assert code == 0
    stdout = capsys.readouterr().out
    if output_format == "json":
        assert "\033" not in stdout
        summary = json.loads(stdout)
        assert summary["source_mode"] == "fixture" and summary["counts"] == {"PASS": 50}
    else:
        assert "50 bản ghi / 20 mã" in stdout and "FIXTURE" in stdout and "\033[" in stdout
    assert len(json.loads((tmp_path / 'run/results.json').read_text())) == 50
