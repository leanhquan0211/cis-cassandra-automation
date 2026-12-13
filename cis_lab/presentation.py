"""Shared status colors and a read-only terminal view of validated results."""
import os
import re
import shutil
import sys
import unicodedata

from checks.access.common import STATUSES, redact, validate_results
from checks.access.report_text import STATUS_NAMES


STATUS_STYLES = {
    "PASS": {"fg": "#166534", "bg": "#dcfce7", "ansi": "32"},
    "FAIL": {"fg": "#b91c1c", "bg": "#fee2e2", "ansi": "31"},
    "NEEDS_REVIEW": {"fg": "#854d0e", "bg": "#fef3c7", "ansi": "33"},
    "ERROR": {"fg": "#7e22ce", "bg": "#f3e8ff", "ansi": "35"},
    "NOT_IMPLEMENTED": {"fg": "#1d4ed8", "bg": "#dbeafe", "ansi": "34"},
    "NOT_APPLICABLE": {"fg": "#475569", "bg": "#f1f5f9", "ansi": "90"},
    "NO_RESULT": {"fg": "#64748b", "bg": "#f8fafc", "ansi": "90"},
}


def status_label(status):
    return status + " — " + STATUS_NAMES[status]


def _plain(value):
    value = re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", str(value))
    return "".join(" " if unicodedata.category(char) == "Cf" else char for char in value)


def _use_color(mode, stream):
    if mode not in {"auto", "always", "never"}:
        raise ValueError("Unknown color mode")
    if mode != "auto":
        return mode == "always"
    return ("NO_COLOR" not in os.environ and os.environ.get("TERM") != "dumb"
            and bool(getattr(stream, "isatty", lambda: False)()))


def print_terminal_report(results, *, stream=None, color="auto", out=None, stored=False):
    """Never changes results or connects to nodes. Colors are presentation only."""
    stream = sys.stdout if stream is None else stream
    rows = redact(validate_results(results))
    colored = _use_color(color, stream)

    def paint(text, status):
        return f'\033[{STATUS_STYLES[status]["ansi"]}m{text}\033[0m' if colored else text

    fixture = any("FIXTURE" in row["evidence"].upper() or "SIMULATED" in row["evidence"].upper() for row in rows)
    print("KẾT QUẢ AUDIT CASSANDRA" + (" — FIXTURE / DỮ LIỆU GIẢ LẬP" if fixture else ""), file=stream)
    if stored:
        print("Kết quả đã lưu — không thu thập lại dữ liệu từ node.", file=stream)
    if rows:
        print("Run: " + _plain(rows[0]["run_id"]), file=stream)
    print(f'{len(rows)} bản ghi / {len({r["control_id"] for r in rows})} mã tiêu chí', file=stream)
    legend = [paint(status_label(status), status) for status in STATUSES]
    print(" | ".join(legend), file=stream)
    columns = [("CIS", 5), ("A/M", 3), ("TV", 3), ("Scope", 7), ("Máy/cụm", 18), ("Trạng thái", 16)]
    print("  ".join(name.ljust(width) for name, width in columns) + "  Lý do", file=stream)
    reason_width = max(20, min(80, shutil.get_terminal_size((140, 24)).columns - 66))
    for row in sorted(rows, key=lambda r: (tuple(map(int, r["control_id"].split("."))), r["target"])):
        values = [row["control_id"], row["cis_status"], row["owner"], row["scope"], row["target"], row["status"]]
        cells = []
        for index, (value, (_, width)) in enumerate(zip(values, columns)):
            value = _plain(value)
            value = value if len(value) <= width else value[:width - 1] + "…"
            cell = value.ljust(width)
            cells.append(paint(cell, row["status"]) if index == 5 else cell)
        reason = _plain(row["reason"])
        if len(reason) > reason_width:
            reason = reason[:reason_width - 1] + "…"
        print("  ".join(cells) + "  " + reason, file=stream)
    counts = {status: sum(row["status"] == status for row in rows) for status in STATUSES}
    print("Tổng: " + " | ".join(paint(f"{status}={count}", status) for status, count in counts.items()), file=stream)
    if out is not None:
        print("Kết quả: " + _plain(out), file=stream)
