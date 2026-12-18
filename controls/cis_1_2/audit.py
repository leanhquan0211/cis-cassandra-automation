"""CIS 1.2. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.control_utils import version_review


# Đọc phiên bản và nhà cung cấp JVM đang chạy Cassandra.
def collect(ctx):
    return ctx.fact("java")


# Đối chiếu JVM với hồ sơ cập nhật và tương thích được duyệt.
def evaluate(data, policy):
    return version_review(data, policy, "1.2")
