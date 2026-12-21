"""The sole version 2 audit pipeline, for single controls, groups or all."""

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
import uuid
from config.render import load_mapping
from cis_lab.inputs import (
    digest,
    load_credentials,
    nodes_from_inventory,
    write_json,
    source_manifest,
)
from cis_lab.model import Outcome, InputError
from cis_lab.registry import select
from cis_lab.transport import SSHTransport, source_bundle
from cis_lab.redaction import redact


# Lấy thời điểm UTC dạng ISO để ghi metadata.
def utcnow():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


# Gọi evaluator từng mã và tổng hợp scope node/cụm.
def evaluate_control(control, captures, policy):
    for name, capture in captures.items():
        if capture.get("ok") is not True:
            return Outcome(
                "ERROR",
                {
                    "failed_node": name,
                    "error": capture.get("error", "COLLECTION_FAILED"),
                },
                "Readable evidence",
                "Không thu thập được bằng chứng cần thiết",
            )
    values = {name: item["data"] for name, item in captures.items()}
    if not values:
        raise ValueError("No observations")
    if control.scope == "cluster" and control.id in {"3.3", "3.7", "3.8"}:
        # Roles are cluster-wide. Compare all selected endpoints before evaluation.
        serialized = {
            json.dumps(
                {key: value.get(key) for key in ("roles", "permissions")},
                sort_keys=True,
                default=str,
            )
            for value in values.values()
        }
        names = {value.get("cluster_name") for value in values.values()}
        ids = {value.get("host_id") for value in values.values()}
        if (
            len(serialized) != 1
            or len(names) != 1
            or None in names
            or None in ids
            or len(ids) != len(values)
        ):
            return Outcome(
                "ERROR",
                {"nodes": list(values)},
                "Consistent complete cluster role observations",
                "Các endpoint chưa xác lập cùng dữ liệu role và danh tính cụm",
            )
    outcomes = []
    for node, data in values.items():
        try:
            result = control.implementation().evaluate(data, policy)
        except Exception:
            result = Outcome(
                "ERROR",
                None,
                None,
                "Dữ liệu thu thập hoặc căn cứ đánh giá không hợp lệ",
            )
        outcomes.append((node, result))
    priority = {"ERROR": 0, "FAIL": 1, "NEEDS_REVIEW": 2, "PASS": 3}
    node, result = min(outcomes, key=lambda item: priority[item[1].status])
    if control.scope == "cluster":
        return Outcome(
            result.status,
            {
                "node_observations": {
                    n: {"status": r.status, "actual": r.actual, "reason": r.reason}
                    for n, r in outcomes
                }
            },
            result.expected,
            result.reason,
        )
    return result


# Điều phối thu thập, đánh giá và ghi một lượt audit độc lập.
def audit(args):
    controls = select(
        controls=getattr(args, "controls", None), modules=getattr(args, "modules", None)
    )
    for control in controls:
        implementation = control.implementation()
        if not callable(getattr(implementation, "collect", None)) or not callable(
            getattr(implementation, "evaluate", None)
        ):
            raise ValueError("Missing audit implementation")
    inventory, nodes, complete_nodes = nodes_from_inventory(
        args.inventory, getattr(args, "limit", None)
    )
    policy = load_mapping(args.policy)
    output = Path(args.out)
    if output.exists() and any(output.iterdir()):
        raise InputError(
            "Thư mục --out đã có dữ liệu. Dùng thư mục mới, không ghi đè lượt audit cũ."
        )
    from cis_lab.review import default_review_file, validate_review_file

    review_file = validate_review_file(
        getattr(args, "review_file", None) or default_review_file(),
        forbidden=(
            args.inventory,
            args.policy,
            getattr(args, "credentials_file", None),
            getattr(args, "fixture", None),
        ),
    )
    hashes = {}
    for p in (args.inventory, args.policy):
        hashes[str(Path(p).resolve())] = digest(p)
    source_hashes = source_manifest()
    fixture_path = getattr(args, "fixture", None)
    confirmation = None
    if getattr(args, "confirm_manual", False):
        hours = getattr(args, "valid_hours", 24)
        if type(hours) is not int or not 1 <= hours <= 168:
            raise InputError("--valid-hours phải từ 1 đến 168 giờ.")
        if review_file.exists():
            from cis_lab.review import submit_workspace

            confirmation = submit_workspace(
                review_file,
                confirm=True,
                valid_hours=hours,
                only_if_changed=True,
                expected_context={
                    "inventory_sha256": digest(args.inventory),
                    "policy_sha256": digest(args.policy),
                    "source_mode": "fixture" if fixture_path else "ssh",
                    "source_hashes": source_hashes,
                },
            )
        if confirmation:
            print(
                "Đã xác nhận Manual đã lưu. Đang thu thập lại để đối chiếu ngữ cảnh mới."
            )
            print("Hồ sơ xác nhận:", confirmation)
        else:
            print("Không có quyết định Manual mới cần gửi. Tiếp tục audit.")
    observations = {}
    metadata = {}
    started = time.perf_counter()
    if fixture_path:
        fixture = json.loads(Path(fixture_path).read_text(encoding="utf-8"))
        if fixture.get("format") != "cis-observations-v2":
            raise ValueError("Use an explicit version 2 observation fixture")
        if any(n not in fixture["nodes"] for n in nodes):
            raise ValueError("Fixture lacks selected node")
        for name in nodes:
            observations[name] = fixture["nodes"][name]["observations"]
            metadata[name] = fixture["nodes"][name].get("metadata", {})
    else:
        credentials = load_credentials(getattr(args, "credentials_file", None))
        platform = policy.get("platform", {})
        transport = SSHTransport(
            nodes,
            credentials=credentials,
            become=getattr(args, "become", False),
            ssh_config=getattr(args, "ssh_config", None),
            timeout=getattr(args, "timeout", 120),
            service_user=platform.get("dedicated_user", "cassandra"),
            service_group=platform.get("dedicated_group", "cassandra"),
        )
        for name in nodes:
            try:
                result = transport.request(name, controls=[c.id for c in controls])
                observations[name] = result["observations"]
                metadata[name] = result["metadata"]
            except Exception:
                observations[name] = {
                    c.id: {"ok": False, "error": "SSH_OR_NODE_OPERATION_FAILED"}
                    for c in controls
                }
                metadata[name] = {}
    run_id = "run-" + uuid.uuid4().hex
    stamp = utcnow()
    rows = []
    for control in controls:
        if control.scope == "cluster":
            targets = [
                inventory["all"]
                .get("vars", {})
                .get("cluster_name", "inventory-cluster")
            ]
        else:
            targets = list(nodes)
        for target in targets:
            if control.scope == "cluster":
                selected = list(nodes)
            else:
                selected = [target]
            captures = {
                n: observations[n].get(
                    control.id, {"ok": False, "error": "MISSING_OBSERVATION"}
                )
                for n in selected
            }
            result = evaluate_control(control, captures, policy)
            pending = control.assessment == "M" and result.status == "PASS"
            if pending:
                status = "NEEDS_REVIEW"
            else:
                status = result.status
            rows.append(
                redact(
                    {
                        "schema_version": "2.0",
                        "run_id": run_id,
                        "timestamp_utc": stamp,
                        "control_id": control.id,
                        "owner": control.owner,
                        "cis_status": control.assessment,
                        "scope": control.scope,
                        "target": target,
                        "status": status,
                        "technical_status": result.status,
                        "review_state": (
                            "pending"
                            if pending
                            else (
                                "required"
                                if control.assessment == "M"
                                else "not_required"
                            )
                        ),
                        "actual": result.actual,
                        "expected": result.expected,
                        "reason": (
                            "Điều kiện kỹ thuật đáp ứng, cần người xác nhận Manual theo checklist"
                            if pending
                            else result.reason
                        ),
                        "technical_reason": result.reason,
                        "policy_ref": str(args.policy),
                        "evidence": ("FIXTURE/SIMULATED: " if fixture_path else "SSH: ")
                        + ", ".join(
                            "evidence/" + n + "-" + control.id + ".json"
                            for n in selected
                        ),
                        "duration_ms": round(
                            (time.perf_counter() - started)
                            * 1000
                            / max(1, len(controls)),
                            3,
                        ),
                    }
                )
            )
    if any(digest(path) != value for path, value in hashes.items()):
        raise ValueError("Inputs changed during collection")
    if source_manifest() != source_hashes:
        raise ValueError("Source changed during collection")
    from cis_lab.validation import validate_results

    validate_results(rows)
    output.mkdir(parents=True, exist_ok=True)
    for node, items in observations.items():
        for control in controls:
            write_json(
                output / "evidence" / (node + "-" + control.id + ".json"),
                redact(
                    items.get(control.id, {"ok": False, "error": "MISSING_OBSERVATION"})
                ),
            )
    meta = {
        "schema_version": "2.0",
        "run_id": run_id,
        "timestamp_utc": stamp,
        "source_mode": "fixture" if fixture_path else "ssh",
        "manual_confirmation": str(confirmation) if confirmation else None,
        "inventory": str(Path(args.inventory).resolve()),
        "policy_ref": str(Path(args.policy).resolve()),
        "inventory_sha256": digest(args.inventory),
        "policy_sha256": digest(args.policy),
        "results_sha256": "",
        "source_hashes": source_hashes,
        "source_bundle_sha256": hashlib.sha256(source_bundle()).hexdigest(),
        "controls": [c.id for c in controls],
        "modules": sorted({c.module for c in controls}),
        "node_targets": list(nodes),
        "cluster_target": inventory["all"]
        .get("vars", {})
        .get("cluster_name", "inventory-cluster"),
        "complete_inventory": complete_nodes,
        "full_benchmark": len(controls) == 20 and complete_nodes,
        "node_metadata": metadata,
        "counts": dict(Counter(r["status"] for r in rows)),
    }
    meta["service_identity"] = {
        key: policy.get("platform", {}).get(key, "cassandra")
        for key in ("dedicated_user", "dedicated_group")
    }
    from cis_lab.review_reuse import inherit

    meta["manual_fingerprints"] = inherit(rows, meta, observations, review_file)
    rows = redact(rows)
    meta["counts"] = dict(Counter(row["status"] for row in rows))
    validate_results(rows)
    write_json(output / "results.json", rows)
    meta["results_sha256"] = digest(output / "results.json")
    write_json(output / "run.json", meta)
    if not fixture_path:
        from cis_lab.provenance import attest

        attest(output, meta)
    findings = [r for r in rows if r["status"] != "PASS"]
    write_json(output / "findings.json", findings)
    candidates = []
    for row in rows:
        capability = (
            next(c for c in controls if c.id == row["control_id"])
            .implementation("remediation")
            .CAPABILITY
        )
        if row["technical_status"] in {"FAIL", "NEEDS_REVIEW"}:
            candidates.append(
                {
                    "control_id": row["control_id"],
                    "target": row["target"],
                    "supported": capability["supported"],
                    "reason": capability["reason"],
                }
            )
    write_json(
        output / "remediation-input.json",
        {
            "schema_version": "2.0",
            "audit_dir": str(output.resolve()),
            "run_id": run_id,
            "results_sha256": meta["results_sha256"],
            "policy_sha256": meta["policy_sha256"],
            "candidates": candidates,
        },
    )
    write_json(
        output / "review-requests.json",
        [
            {
                "control_id": r["control_id"],
                "target": r["target"],
                "technical_status": r["technical_status"],
                "checklist": "controls/cis_"
                + r["control_id"].replace(".", "_")
                + "/review.yml",
            }
            for r in rows
            if r["cis_status"] == "M" and r["status"] == "NEEDS_REVIEW"
        ],
    )
    from cis_lab.report import generate_html_report, summarize_results
    from cis_lab.presentation import print_terminal_report

    write_json(output / "summary.json", summarize_results(rows))
    generate_html_report(rows, output / "report.html")
    from cis_lab.review import prepare_workspace

    prepare_workspace(output, review_file)
    print_terminal_report(rows, color=getattr(args, "color", "auto"), out=str(output))
    inherited = sum("manual_review" in row for row in rows)
    print("File xác nhận Manual:", review_file)
    if inherited:
        print("Manual kế thừa xác nhận còn hiệu lực:", inherited)
    return exit_status(rows)


# Chọn mã thoát theo ERROR, FAIL, NEEDS_REVIEW hoặc PASS.
def exit_status(rows):
    states = set()
    for r in rows:
        states.add(r["status"])
    if "ERROR" in states:
        return 2
    else:
        if "FAIL" in states:
            return 1
        else:
            return 3 if "NEEDS_REVIEW" in states else 0
