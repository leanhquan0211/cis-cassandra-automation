"""Shared status colors and a read-only terminal view of validated results."""

import os
import re
import shutil
import sys
import unicodedata

from cis_lab.model import STATUSES
from cis_lab.redaction import redact
from cis_lab.validation import validate_results
from cis_lab.report import LABELS

# Small read-only display adapter for saved schema-1 JSON. No legacy evaluators.
STATUS_NAMES = {
    **LABELS,
    "NOT_IMPLEMENTED": "Chưa triển khai",
    "NOT_APPLICABLE": "Không áp dụng",
}


STATUS_STYLES = {
    "PASS": {"fg": "#166534", "bg": "#dcfce7", "ansi": "32"},
    "FAIL": {"fg": "#b91c1c", "bg": "#fee2e2", "ansi": "31"},
    "NEEDS_REVIEW": {"fg": "#854d0e", "bg": "#fef3c7", "ansi": "33"},
    "ERROR": {"fg": "#7e22ce", "bg": "#f3e8ff", "ansi": "35"},
    "NOT_IMPLEMENTED": {"fg": "#1d4ed8", "bg": "#dbeafe", "ansi": "34"},
    "NOT_APPLICABLE": {"fg": "#475569", "bg": "#f1f5f9", "ansi": "90"},
    "NO_RESULT": {"fg": "#64748b", "bg": "#f8fafc", "ansi": "90"},
}


# Đổi mã trạng thái sang nhãn hiển thị cho người đọc.
def status_label(status):
    return status + " — " + STATUS_NAMES[status]


# Làm sạch văn bản để in một hàng terminal an toàn.
def _plain(value):
    value = re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", str(value))
    return "".join(
        " " if unicodedata.category(char) == "Cf" else char for char in value
    )


# Chọn có dùng màu theo tham số và khả năng terminal.
def _use_color(mode, stream):
    if mode not in {"auto", "always", "never"}:
        raise ValueError("Unknown color mode")
    if mode != "auto":
        return mode == "always"
    return (
        "NO_COLOR" not in os.environ
        and os.environ.get("TERM") != "dumb"
        and bool(getattr(stream, "isatty", lambda: False)())
    )


# Never changes results or connects to nodes. Colors are presentation only.
def print_terminal_report(
    results, *, stream=None, color="auto", out=None, stored=False
):
    if stream is None:
        stream = sys.stdout
    else:
        stream = stream
    rows = redact(validate_results(results))
    colored = _use_color(color, stream)

    # Thêm màu cho văn bản mà không đổi giá trị trạng thái.
    def paint(text, status):
        if colored:
            return f"\x1b[{STATUS_STYLES[status]['ansi']}m{text}\x1b[0m"
        else:
            return text

    fixture = any(
        "FIXTURE" in row["evidence"].upper() or "SIMULATED" in row["evidence"].upper()
        for row in rows
    )
    print(
        "KẾT QUẢ AUDIT CASSANDRA" + (" — FIXTURE / DỮ LIỆU GIẢ LẬP" if fixture else ""),
        file=stream,
    )
    if stored:
        print("Kết quả đã lưu — không thu thập lại dữ liệu từ node.", file=stream)
    if rows:
        print("Run: " + _plain(rows[0]["run_id"]), file=stream)
    print(
        f'{len(rows)} bản ghi / {len({r["control_id"] for r in rows})} mã tiêu chí',
        file=stream,
    )
    if any((row.get("schema_version") == "1.0" for row in rows)):
        displayed_statuses = (*STATUSES, "NOT_IMPLEMENTED", "NOT_APPLICABLE")
    else:
        displayed_statuses = STATUSES
    legend = [paint(status_label(status), status) for status in displayed_statuses]
    print(" | ".join(legend), file=stream)
    columns = [
        ("CIS", 5),
        ("A/M", 3),
        ("TV", 3),
        ("Scope", 7),
        ("Máy/cụm", 18),
        ("Trạng thái", 16),
    ]
    print(
        "  ".join(name.ljust(width) for name, width in columns) + "  Lý do", file=stream
    )
    reason_width = max(20, min(80, shutil.get_terminal_size((140, 24)).columns - 66))
    for row in sorted(
        rows, key=lambda r: (tuple(map(int, r["control_id"].split("."))), r["target"])
    ):
        values = [
            row["control_id"],
            row["cis_status"],
            row["owner"],
            row["scope"],
            row["target"],
            row["status"],
        ]
        cells = []
        for index, (value, (_, width)) in enumerate(zip(values, columns)):
            value = _plain(value)
            if len(value) <= width:
                value = value
            else:
                value = value[: width - 1] + "…"
            cell = value.ljust(width)
            cells.append(paint(cell, row["status"]) if index == 5 else cell)
        reason = _plain(row["reason"])
        if len(reason) > reason_width:
            reason = reason[: reason_width - 1] + "…"
        print("  ".join(cells) + "  " + reason, file=stream)
    counts = {
        status: sum(row["status"] == status for row in rows)
        for status in displayed_statuses
    }
    print(
        "Tổng: "
        + " | ".join(
            paint(f"{status}={count}", status) for status, count in counts.items()
        ),
        file=stream,
    )
    if out is not None:
        print("Kết quả: " + _plain(out), file=stream)


# In kế hoạch ngắn cho người vận hành, giữ snapshot kiểm tra trong file gốc.
def print_plan_summary(plan, path, *, stream=None):
    stream = stream or sys.stdout
    print(
        "KẾ HOẠCH " + ("FAULT" if plan["kind"] == "fault" else "REMEDIATION"),
        file=stream,
    )
    if plan["test_only"]:
        print("FIXTURE / DỮ LIỆU GIẢ LẬP — không apply live.", file=stream)
    print(
        "Engine:",
        _plain(plan["engine"]),
        "| Hết hạn:",
        _plain(plan["expires_at_utc"]),
        file=stream,
    )
    print("CIS    Máy/cụm             Thao tác", file=stream)
    for action in plan["actions"]:
        parameters = action["parameters"]
        # Chỉ hiện loại thao tác, không in nội dung credential hoặc snapshot ACL/hash.
        operation = parameters.get(
            "operation", parameters.get("kind", "áp dụng cấu hình đã lập")
        )
        if action["control_id"] == "4.1":
            operation = (
                "ROOT logging OFF"
                if plan["kind"] == "fault"
                else "bật logging theo policy"
            )
        elif action["control_id"] == "4.2":
            operation = (
                "tắt audit logging" if plan["kind"] == "fault" else "bật audit logging"
            )
        elif plan["engine"] == "cql_fault":
            operation = "tạo role thử NOLOGIN" + (
                " / SUPERUSER" if action["control_id"] == "3.1" else ""
            )
        print(
            f'{_plain(action["control_id"]):<5}  {_plain(action["target"]):<18}  {_plain(operation)}',
            file=stream,
        )
        for change in parameters.get("operations", []):
            fields = [
                f"{key}={_plain(str(change[key]))}"
                for key in (
                    "operation",
                    "role",
                    "parent",
                    "resource",
                    "permission",
                    "value",
                )
                if key in change and (key != "value" or type(change[key]) is bool)
            ]
            print("       " + " | ".join(fields), file=stream)
    for label, key in (("Bị chặn", "blocked"), ("Bỏ qua", "skipped")):
        entries = plan.get(key, [])
        print(f"{label}: {len(entries)}", file=stream)
        for item in entries:
            print("  " + _plain(str(item)), file=stream)
    print("Tổng thao tác:", len(plan["actions"]), file=stream)
    if any(action.get("signed_approval_required") for action in plan["actions"]):
        print("Yêu cầu approval có chữ ký tin cậy trước apply.", file=stream)
    print("Hồ sơ đầy đủ:", _plain(path), file=stream)
    print(
        "Xem chi tiết nếu cần: python -m demos.remediation show-plan --plan",
        _plain(path),
        "--details",
        file=stream,
    )
