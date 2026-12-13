"""Shared assessment scope; a cluster conclusion requires all selected endpoints."""

CLUSTER_CONTROLS = frozenset({"3.3", "3.6", "3.7", "3.8", "5.1"})


def control_scope(control):
    return "cluster" if control in CLUSTER_CONTROLS else "node"
