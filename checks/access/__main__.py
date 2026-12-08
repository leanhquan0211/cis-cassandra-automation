"""TV3 standalone entrypoint, leaving TV1's main runner untouched."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
import uuid
from . import run_all_checks
from .collector import CollectionError, SSHCollector, inventory_nodes, load_credentials
from .common import redact, result, validate_results
from .controls.cis_3_5_listen_addresses import evaluate_network
from .plan import build_plan
from .policy import parse_yaml
from .remediation import (
    RemediationError,
    apply_revocation,
    approval_template,
    audit_metadata,
    build_revoke_plan,
    write_new_json,
)
from cis_lab.report import generate_html_report, generate_pdf_report, summarize_results, write_json_results


def audit(args):
    policy_bytes = Path(args.policy).read_bytes()
    inventory_bytes = Path(args.inventory).read_bytes()
    policy = parse_yaml(policy_bytes)
    inventory = parse_yaml(inventory_bytes)
    nodes = inventory_nodes(inventory)
    collector = SSHCollector(
        inventory,
        args.ssh_config,
        credentials=load_credentials(args.credentials_file),
        timeout=args.timeout,
    )
    cluster_endpoint = args.cluster_endpoint or next(iter(nodes))
    if cluster_endpoint not in nodes:
        raise ValueError("Cluster endpoint must be in inventory")
    cluster = inventory.get("all", {}).get("vars", {}).get("cluster_name", "inventory-cluster")
    run_id = args.run_id or "tv3-" + uuid.uuid4().hex
    out = Path(args.out)
    results_path = out / "results.json"
    if results_path.exists():
        raise ValueError("Output run already exists; choose a new run directory")

    rows = run_all_checks(
        cluster_endpoint, policy, collector=collector, run_id=run_id, policy_ref=args.policy,
    )
    for row in rows:
        if row["scope"] == "cluster":
            row["target"] = cluster

    for target in nodes:
        if target == cluster_endpoint:
            continue
        started_at = time.perf_counter()
        try:
            observation = collector.collect(target, "network")
            status, actual, expected, reason = evaluate_network(observation, policy)
            evidence = observation["evidence"]
        except Exception as error:
            status, actual, expected = "ERROR", None, None
            reason = f"Network collection failed ({type(error).__name__})"
            evidence = f"No compliance conclusion; SSH/probe failed for {target}"
        rows.append(result(
            "3.5", target, status, actual, expected, reason,
            run_id=run_id,
            policy_ref=args.policy,
            evidence=evidence,
            duration_ms=(time.perf_counter() - started_at) * 1000,
        ))

    evidence_dir = out / "evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    for (target, kind), observation in collector.cache.items():
        path = evidence_dir / f"{target}-{kind}.json"
        path.write_text(json.dumps(redact(observation), ensure_ascii=False, indent=2) + "\n")
        for row in rows:
            control_id = row["control_id"]
            matching = (
                (control_id in ("3.3", "3.7", "3.8") and kind == "roles" and target == cluster_endpoint)
                or (control_id == "3.5" and kind == "network" and row["target"] == target)
                or (control_id == "3.6" and kind == "datacenter")
            )
            if matching:
                row["evidence"] = f"evidence/{path.name}; " + row["evidence"]

    write_json_results(rows, results_path)
    generate_html_report(rows, out / "report.html")
    pdf_path = out / "report.pdf"
    generate_pdf_report(rows, pdf_path, source_path=results_path)
    summary = summarize_results(rows)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    plan = build_plan(rows, policy_bytes)
    plan_bytes = (json.dumps(plan, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    (out / "plan.json").write_bytes(plan_bytes)
    (out / "plan.sha256").write_text(hashlib.sha256(plan_bytes).hexdigest() + "\n")
    metadata = audit_metadata(
        run_id, cluster_endpoint, inventory_bytes, policy_bytes,
        results_path, evidence_dir / f"{cluster_endpoint}-roles.json",
    )
    write_new_json(out / "run.json", metadata)
    print(json.dumps({
        "run_id": run_id,
        "out": str(out),
        "report_pdf": str(pdf_path),
        "statuses": summary["status_counts"],
    }, ensure_ascii=False))
    return 2 if any(row["status"] == "ERROR" for row in rows) else 0


def apply(args):
    inventory = Path(args.inventory).read_bytes()
    collector = SSHCollector(
        parse_yaml(inventory),
        args.ssh_config,
        credentials=load_credentials(args.credentials_file),
        timeout=args.timeout,
    )
    with Path(args.out).open("x") as output:
        try:
            outcome = apply_revocation(
                Path(args.plan).read_bytes(), Path(args.approval).read_bytes(),
                args.signature, args.allowed_signers, inventory,
                Path(args.policy).read_bytes(), collector,
            )
        except Exception as error:
            detail = str(error) if isinstance(error, (RemediationError, CollectionError)) else type(error).__name__
            json.dump({"mode": "apply", "status": "ERROR", "reason": detail}, output, indent=2)
            output.write("\n")
            raise
        json.dump(outcome, output, indent=2)
        output.write("\n")
    print(json.dumps(outcome))
    return 0


def report_matrix(matrix_path, output_path):
    from .pdf_report import generate_comparison_pdf

    if Path(output_path).suffix.lower() != ".pdf":
        raise ValueError("Comparison output must be PDF")
    matrix = json.loads(matrix_path.read_text())
    cases = {}
    for case in matrix["matrix"]:
        name = case["scenario"]
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name) or name in cases:
            raise ValueError("Invalid scenario")
        rows = json.loads((matrix_path.parent / name / "results.json").read_text())
        counts = summarize_results(rows)["status_counts"]
        if any(count != case.get(status, 0) for status, count in counts.items()):
            raise ValueError("Matrix/results count mismatch")
        cases[name] = rows
    if not cases:
        raise ValueError("No comparison cases")
    generate_comparison_pdf(cases, output_path, source_path=matrix_path)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description="TV3 access audit, reports and approved table-permission revocation")
    commands = parser.add_subparsers(dest="command", required=True)

    audit_parser = commands.add_parser("audit")
    audit_parser.add_argument("--inventory", required=True)
    audit_parser.add_argument("--policy", required=True)
    audit_parser.add_argument("--ssh-config", required=True)
    audit_parser.add_argument("--credentials-file")
    audit_parser.add_argument("--cluster-endpoint")
    audit_parser.add_argument("--out", required=True)
    audit_parser.add_argument("--run-id")
    audit_parser.add_argument("--timeout", type=int, default=75)

    revoke = commands.add_parser("plan-revoke")
    for flag in ("--audit-dir", "--policy", "--out"):
        revoke.add_argument(flag, required=True)
    approval = commands.add_parser("approval-template")
    approval.add_argument("--plan", required=True)
    approval.add_argument("--out", required=True)
    operation = commands.add_parser("apply")
    for flag in ("--plan", "--approval", "--signature", "--allowed-signers", "--policy", "--inventory",
                 "--ssh-config", "--credentials-file", "--out"):
        operation.add_argument(flag, required=True)
    operation.add_argument("--timeout", type=int, default=75)
    plan_parser = commands.add_parser("plan")
    plan_parser.add_argument("--out", required=True)
    plan_parser.add_argument("--input", required=True)
    plan_parser.add_argument("--policy", required=True)

    report_parser = commands.add_parser("report")
    report_parser.add_argument("--out", required=True)
    source = report_parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input")
    source.add_argument("--matrix")

    args = parser.parse_args()
    try:
        if args.command == "audit":
            return audit(args)
        if args.command == "apply":
            return apply(args)
        if args.command == "plan-revoke":
            write_new_json(args.out, build_revoke_plan(args.audit_dir, Path(args.policy).read_bytes()))
            return 0
        if args.command == "approval-template":
            write_new_json(args.out, approval_template(Path(args.plan).read_bytes()))
            return 0
        if args.command == "report" and args.matrix:
            report_matrix(Path(args.matrix), args.out)
            return 0
        rows = json.loads(Path(args.input).read_text())
        validate_results(rows)
        if args.command == "report":
            suffix = Path(args.out).suffix.lower()
            if suffix == ".pdf":
                generate_pdf_report(rows, args.out, source_path=args.input)
            elif suffix in (".html", ".htm"):
                generate_html_report(rows, args.out)
            else:
                raise ValueError("Report output must end in .pdf or .html")
        else:
            plan = build_plan(rows, Path(args.policy).read_bytes())
            Path(args.out).write_text(json.dumps(plan, indent=2) + "\n")
        return 0
    except (RemediationError, CollectionError) as error:
        print("TV3 execution error: " + str(error), file=sys.stderr)
        return 1
    except Exception as error:
        print(
            "TV3 execution error: " + type(error).__name__ + "; check configuration and input contracts",
            file=sys.stderr,
        )
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
