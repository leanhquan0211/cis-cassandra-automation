"""Version 2 assessment outcomes. Capabilities are not assessment statuses."""

from dataclasses import dataclass
from typing import Any

STATUSES = ("PASS", "FAIL", "NEEDS_REVIEW", "ERROR")


class InputError(ValueError):
    """An actionable, deliberately secret-free message for the CLI user."""


@dataclass(frozen=True)
class Outcome:
    status: str
    actual: Any
    expected: Any
    reason: str

    # Từ chối Outcome có trạng thái ngoài bốn giá trị được hỗ trợ.
    def __post_init__(self):
        if self.status not in STATUSES:
            raise ValueError("Unknown assessment status")


# Tạo Outcome PASS hoặc FAIL từ điều kiện kỹ thuật đã đánh giá.
def decide(condition, actual, expected, reason):
    return Outcome("PASS" if condition else "FAIL", actual, expected, reason)


# Tạo Outcome NEEDS_REVIEW cùng dữ liệu và căn cứ còn thiếu.
def review(actual, expected, reason):
    return Outcome("NEEDS_REVIEW", actual, expected, reason)
