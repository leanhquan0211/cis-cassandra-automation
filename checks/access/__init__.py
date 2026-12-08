"""TV3 access checks. Người thực hiện: Doan Van Tai.

The original two-argument entrypoint is preserved. TV1 can inject a collector
or pre-collected snapshot; no dependency on unfinished TV2 code is assumed.
"""
import os
import sys
import time
import uuid

from .common import IncompleteObservation, result
from .controls.cis_3_3_privileges import evaluate_privileges, resource_contains
from .controls.cis_3_5_listen_addresses import evaluate_network
from .controls.cis_3_6_datacenter_authorization import datacenter_probe_policy, evaluate_datacenters
from .controls.cis_3_7_user_roles import evaluate_role_memberships
from .controls.cis_3_8_superusers import evaluate_superusers
from .policy import role_closures

ACCESS_CHECKS = (
    ("3.3", "roles", evaluate_privileges),
    ("3.5", "network", evaluate_network),
    ("3.8", "roles", evaluate_superusers),
    ("3.6", "datacenter", evaluate_datacenters),
    ("3.7", "roles", evaluate_role_memberships),
)


def run_all_checks(
    target_node,
    policy,
    *,
    collector=None,
    snapshot=None,
    run_id=None,
    policy_ref="policies/lab.yml",
    now=None,
):
    run_id = run_id or "tv3-" + uuid.uuid4().hex
    setup_error = None
    runtime_file = os.environ.get("CIS_LAB_ACCESS_RUNTIME")
    if collector is None and snapshot is None and runtime_file:
        try:
            from .collector import collector_from_runtime_file

            collector = collector_from_runtime_file(runtime_file)
        except Exception as error:
            setup_error = error

    results = []
    for control_id, evidence_kind, evaluate in ACCESS_CHECKS:
        started_at = time.perf_counter()
        try:
            if setup_error is not None:
                raise setup_error

            if snapshot is not None:
                observation = snapshot[evidence_kind]
            elif collector is None:
                raise ValueError("Collector/snapshot not provided")
            elif evidence_kind == "datacenter":
                nodes = getattr(collector, "nodes", (target_node,))
                observation = {node: collector.collect(node, evidence_kind) for node in nodes}
            else:
                observation = collector.collect(target_node, evidence_kind)

            status, actual, expected, reason = evaluate(observation, policy, now)
            if evidence_kind == "datacenter":
                evidence = "Running config and pinned CQL endpoints for datacenter authorization"
            else:
                evidence = observation.get("evidence", "Pre-collected observation")
        except Exception as error:
            status, actual, expected = "ERROR", None, None
            error_code = getattr(error, "code", type(error).__name__)
            reason = f"Collection/evaluation could not complete ({error_code})"
            evidence = f"target={target_node}; collection={evidence_kind}; no compliance conclusion"

        results.append(result(
            control_id,
            target_node,
            status,
            actual,
            expected,
            reason,
            run_id=run_id,
            policy_ref=policy_ref,
            evidence=evidence,
            duration_ms=(time.perf_counter() - started_at) * 1000,
        ))
    return results


checker = evaluator = sys.modules[__name__]
sys.modules[f"{__name__}.checker"] = checker
sys.modules[f"{__name__}.evaluator"] = evaluator
