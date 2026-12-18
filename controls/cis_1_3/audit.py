"""CIS 1.3. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.control_utils import version_review


# Đọc phiên bản Python và revision gói của hệ điều hành.
def collect(ctx):
    return ctx.fact("python")


# Đối chiếu Python với phiên bản và revision distro được duyệt.
def evaluate(data, policy):
    return version_review(data, policy, "1.3")
