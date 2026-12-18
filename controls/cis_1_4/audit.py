"""CIS 1.4. Read CIS.md and EXPLAIN.md for the exact assessment basis."""

from cis_lab.control_utils import version_review


# Đọc phiên bản Cassandra từ nodetool.
def collect(ctx):
    return ctx.fact("cassandra")


# Đối chiếu Cassandra với hồ sơ phiên bản đã rà soát.
def evaluate(data, policy):
    return version_review(data, policy, "1.4")
