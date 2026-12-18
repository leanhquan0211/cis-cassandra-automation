"""Repair disabled loggers using Logback plus explicit runtime updates."""

import xml.etree.ElementTree as ET

CAPABILITY = {
    "supported": True,
    "reason": "Bật lại đúng logger OFF, lưu cấu hình Logback và cập nhật runtime",
}


# Chọn đúng logger OFF và đề xuất bật lại ở mức INFO.
def plan(observation, policy, inputs=None):
    loggers = []
    for logger_name, logger_level in observation["levels"].items():
        if str(logger_level).upper() == "OFF":
            loggers.append(logger_name)
    loggers.sort()
    if not loggers:
        raise ValueError("No disabled logger to repair")
    return {"loggers": loggers, "level": "INFO"}


# Sửa đúng mức logger trong cây XML, giữ các phần tử còn lại.
def render(raw, levels):
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("Unsupported XML declaration")
    root = ET.fromstring(
        raw, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    )
    if len(root.findall("root")) != 1:
        raise ValueError("Ambiguous root logger")
    for name, level in levels.items():
        if level not in {"INFO", "OFF"}:
            raise ValueError("Unapproved logging operation")
        if name == "ROOT":
            element = root.find("root")
        else:
            matches = []
            for logger in root.findall("logger"):
                if logger.get("name") == name:
                    matches.append(logger)
            if len(matches) > 1:
                raise ValueError("Ambiguous logger")
            if matches:
                element = matches[0]
            else:
                element = ET.SubElement(root, "logger", {"name": name})
        element.set("level", level)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


# Chuyển tham số đã duyệt thành mô tả thay đổi để runtime thực thi.
def prepare(ctx, parameters):
    if parameters.get("level") != "INFO" or not parameters.get("loggers"):
        raise ValueError("Invalid logging repair")
    levels = {}
    for logger_name in parameters["loggers"]:
        levels[logger_name] = "INFO"
    path = ctx.logback_path()
    original_content = path.read_bytes()
    repaired_content = render(original_content, levels)
    return {
        "files": {str(path): repaired_content},
        "runtime_levels": levels,
        "restart": True,
    }
