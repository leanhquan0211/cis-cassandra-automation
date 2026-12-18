"""CIS 4.1. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.model import decide


# Chạy nodetool và tách từng hàng logger thành dữ liệu có cấu trúc.
def collect(ctx):
    output = ctx.command(["/opt/cassandra/bin/nodetool", "getlogginglevels"])
    known_levels = {"ALL", "TRACE", "DEBUG", "INFO", "WARN", "ERROR", "OFF"}
    levels = {}

    # Bỏ tiêu đề và chỉ nhận hàng có tên logger cùng mức logging hợp lệ.
    for line in output.splitlines():
        parts = line.split()
        if len(parts) != 2:
            continue

        logger_name = parts[0]
        logger_level = parts[1].upper()
        if logger_level in known_levels:
            levels[logger_name] = logger_level
    if "ROOT" not in levels:
        raise ValueError("No ROOT logger observation")
    return {"levels": levels, "config_file": str(ctx.logback_path())}


# Kiểm tra dữ liệu hợp lệ rồi kết luận có logger OFF hay không.
def evaluate(data, policy):
    levels = data["levels"]
    if not isinstance(levels, dict) or not levels or "ROOT" not in levels:
        raise ValueError("Incomplete logging levels")
    known_levels = {"ALL", "TRACE", "DEBUG", "INFO", "WARN", "ERROR", "OFF"}
    for logger_level in levels.values():
        if not isinstance(logger_level, str):
            raise ValueError("Unknown logging level")
        if logger_level.upper() not in known_levels:
            raise ValueError("Unknown logging level")

    logging_enabled = True
    for logger_level in levels.values():
        if logger_level.upper() == "OFF":
            logging_enabled = False
            break

    return decide(
        logging_enabled,
        data,
        "Observed logging levels are not OFF",
        "CIS 4.1 đánh giá mức logging runtime, không thêm danh sách mức hoặc ROOT lưu làm điều kiện PASS",
    )
