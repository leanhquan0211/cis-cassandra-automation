"""Reuse confirmed Manual decisions against fresh, unchanged observations."""

from copy import deepcopy
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import getpass
import hashlib
import hmac
import json
import os
from pathlib import Path
import tempfile
import threading

from cis_lab.inputs import digest

FORMAT = "cis-manual-review-state-v1"
DEFAULT_HOURS = 24
_LOCAL_LOCK = threading.RLock()


# Khóa giao dịch cache theo thư mục riêng, tránh hai audit ghi đè trạng thái cũ.
@contextmanager
def _state_lock(review_file):
    parent = state_path(review_file).parent
    parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        with _LOCAL_LOCK:
            yield
        return
    import fcntl

    descriptor = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


# Đổi thời điểm có múi giờ thành UTC để so sánh hạn xác nhận.
def _time(value):
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Manual validity needs a timezone")
    return result.astimezone(timezone.utc)


# Chuẩn hóa thứ tự dictionary và các tập dữ liệu dạng list trước khi so sánh.
def _canonical(value):
    if isinstance(value, dict):
        return {key: _canonical(item) for key, item in sorted(value.items())}
    if isinstance(value, list):
        return sorted((_canonical(item) for item in value), key=_encode)
    return value


# Mã hóa dữ liệu có thứ tự ổn định, không đưa secret vào dấu vết báo cáo.
def _encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


# Lấy phần bằng chứng có ý nghĩa, bỏ đúng số đo dao động không quyết định CIS.
def _observation(control, capture, live):
    if capture.get("ok") is not True:
        return None
    data = deepcopy(capture["data"])
    if data.get("review_context_error"):
        return None
    if control == "1.6":
        data.pop("offset_ms", None)
        if live and "clock_config_sha256" not in data:
            return None
    elif control == "3.5":
        config = data["config"]
        port = config.get("storage_port", 7000)
        data = {
            "config": {
                key: config.get(key)
                for key in ("listen_address", "listen_interface", "storage_port")
            },
            "sockets": [
                item for item in data.get("sockets", []) if item["port"] == port
            ],
            "interfaces": data.get("interfaces", {}),
        }
    elif control == "3.6" and live:
        if not {"review_roles", "dc_permissions"} <= data.keys():
            return None
    elif control == "4.2" and live and "audit_options" not in data:
        return None
    return _canonical(data)


# Ràng buộc đúng tiêu chí, máy thật, policy, source, checklist và bằng chứng mới.
def fingerprint(row, meta, observations):
    if row["cis_status"] != "M" or row["technical_status"] != "PASS":
        return None
    selected = meta["node_targets"] if row["scope"] == "cluster" else [row["target"]]
    nodes = {}
    for node in selected:
        machine = meta["node_metadata"].get(node, {}).get("machine_id")
        if not machine:
            return None
        capture = observations.get(node, {}).get(row["control_id"], {})
        data = _observation(row["control_id"], capture, meta["source_mode"] == "ssh")
        if data is None:
            return None
        nodes[node] = {"machine_id": machine, "observation": data}
    context = {
        "control": row["control_id"],
        "scope": row["scope"],
        "target": row["target"],
        "source_mode": meta["source_mode"],
        "inventory": meta["inventory_sha256"],
        "policy": meta["policy_sha256"],
        "source": meta["source_hashes"],
        "nodes": nodes,
        "expected": row["expected"],
    }
    return hashlib.sha256(_encode(_canonical(context)).encode()).hexdigest()


# Chọn đúng một file trạng thái nội bộ bên cạnh file người dùng điền.
def state_path(review_file):
    path = Path(review_file).expanduser().with_suffix(".state.json")
    if path.is_symlink():
        raise ValueError("Manual state must not be a symlink")
    return path


# Chứng thực trạng thái live bằng khóa cục bộ đã dùng cho bằng chứng audit.
def _tag(document):
    from cis_lab.provenance import key

    payload = (FORMAT + "\n" + _encode(document)).encode()
    return hmac.new(key(create=True), payload, hashlib.sha256).hexdigest()


# Đọc cache đúng user/mode, không dùng trạng thái bị sửa hoặc fixture cho live.
def _load(review_file, mode):
    empty = {
        "format": FORMAT,
        "source_mode": mode,
        "operator": getpass.getuser(),
        "entries": {},
    }
    path = state_path(review_file)
    if not path.exists():
        return empty
    if os.name != "nt" and path.stat().st_mode & 0o077:
        raise ValueError("Manual state must be private")
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
        tag = saved.pop("tag", None)
        if any(saved.get(k) != empty[k] for k in ("format", "source_mode", "operator")):
            return empty
        if mode == "ssh" and (
            not isinstance(tag, str) or not hmac.compare_digest(tag, _tag(saved))
        ):
            return empty
        if not isinstance(saved.get("entries"), dict):
            return empty
        return saved
    except (ValueError, TypeError, KeyError):
        return empty


# Ghi nguyên tử cache riêng tư, tách khỏi file xác nhận người dùng được sửa.
def _save(review_file, document):
    value = deepcopy(document)
    if value["source_mode"] == "ssh":
        value["tag"] = _tag(value)
    path = state_path(review_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".manual-state-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


# Kiểm hồ sơ xác nhận gốc còn nguyên, chưa hết hạn và không mang ngày tương lai.
def _valid(entry, now):
    try:
        record = entry["record"]
        return (
            record["operator"] == getpass.getuser()
            and record["decision"] in {"PASS", "FAIL"}
            and _time(record["reviewed_at"]) <= now < _time(entry["valid_until"])
            and digest(entry["archive"]) == entry["archive_sha256"]
            and record in json.loads(Path(entry["archive"]).read_text(encoding="utf-8"))
        )
    except (OSError, ValueError, TypeError, KeyError):
        return False


# Kế thừa quyết định thật còn hiệu lực, hủy mục đã đổi hoặc lỗi thu thập.
def inherit(rows, meta, observations, review_file):
    with _state_lock(review_file):
        return _inherit(rows, meta, observations, review_file)


# Đọc và cập nhật các mục khi đã giữ khóa cache của người vận hành.
def _inherit(rows, meta, observations, review_file):
    state = _load(review_file, meta["source_mode"])
    now = datetime.now(timezone.utc)
    fingerprints = {}
    for row in rows:
        if row["cis_status"] != "M":
            continue
        subject = row["control_id"] + "@" + row["target"]
        current = fingerprint(row, meta, observations)
        fingerprints[subject] = current
        entry = state["entries"].get(subject)
        if not entry:
            continue
        if (
            current is None
            or current != entry.get("fingerprint")
            or entry.get("record", {}).get("test_only")
            != (meta["source_mode"] != "ssh")
            or not _valid(entry, now)
        ):
            del state["entries"][subject]
            continue
        record = entry["record"]
        row.update(
            status=record["decision"],
            review_state="approved" if record["decision"] == "PASS" else "rejected",
            reviewer=record["reviewer"],
            reason="Kế thừa rà soát Manual: " + record["reason"],
            manual_review={
                "kind": "inherited",
                "decision": record["decision"],
                "origin_run_id": record["run_id"],
                "reviewed_at": record["reviewed_at"],
                "valid_until": entry["valid_until"],
                "reviewer": record["reviewer"],
                "answers": record["answers"],
                "reason": record["reason"],
                "fingerprint": current,
            },
        )
    _save(review_file, state)
    return fingerprints


# Lưu chỉ quyết định đã --confirm, không tự gia hạn mục được kế thừa.
def remember(review_file, meta, records, archive, hours, revoked=()):
    with _state_lock(review_file):
        return _remember(review_file, meta, records, archive, hours, revoked)


# Cập nhật quyết định đã công bố trong một giao dịch cache nguyên tử.
def _remember(review_file, meta, records, archive, hours, revoked):
    if type(hours) is not int or not 1 <= hours <= 168:
        raise ValueError("Manual validity must be 1 to 168 hours")
    state = _load(review_file, meta["source_mode"])
    for subject in revoked:
        state["entries"].pop(subject, None)
    fingerprints = meta.get("manual_fingerprints", {})
    for record in records:
        subject = record["control_id"] + "@" + record["target"]
        state["entries"].pop(subject, None)
        current = fingerprints.get(subject)
        if record["decision"] not in {"PASS", "FAIL"} or not current:
            continue
        valid_until = _time(meta["timestamp_utc"]) + timedelta(hours=hours)
        if valid_until <= datetime.now(timezone.utc):
            continue
        state["entries"][subject] = {
            "fingerprint": current,
            "record": record,
            "valid_until": valid_until.isoformat(),
            "archive": str(Path(archive).resolve()),
            "archive_sha256": digest(archive),
        }
    _save(review_file, state)


# Thu hồi cache cho lần audit kế tiếp, không sửa báo cáo hay xác nhận lịch sử.
def reset(review_file):
    with _state_lock(review_file):
        return _reset(review_file)


# Xóa hiệu lực cache trong khóa giao dịch, không xóa hồ sơ người rà soát.
def _reset(review_file):
    path = state_path(review_file)
    if path.exists():
        value = json.loads(path.read_text(encoding="utf-8"))
        if value.get("format") != FORMAT:
            raise ValueError("Refusing to reset an unrelated file")
        value = {key: value[key] for key in ("format", "source_mode", "operator")}
        value["entries"] = {}
        _save(review_file, value)
    return path
