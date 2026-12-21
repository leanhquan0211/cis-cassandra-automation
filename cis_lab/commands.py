"""Public version 2 CLI. Selection, review and mutation are explicit operations."""

import argparse
import json
import os
from pathlib import Path
import sys
from cis_lab.registry import CONTROLS
from cis_lab.model import InputError


# Đọc tham số CLI rồi gọi đúng audit, report, review hoặc remediation.
def main(argv=None):
    os.umask(0o077)
    parser = argparse.ArgumentParser(
        description="CIS Cassandra v1.3.0 — audit, review and bounded remediation"
    )
    subs = parser.add_subparsers(dest="command", required=True)
    audit = subs.add_parser("audit")
    chosen = audit.add_mutually_exclusive_group()
    chosen.add_argument(
        "--control",
        "--controls",
        dest="controls",
        help="One or comma-separated CIS IDs",
    )
    chosen.add_argument(
        "--module", "--modules", dest="modules", help="One or comma-separated modules"
    )
    chosen.add_argument("--all", action="store_true", help="All twenty controls")
    audit.add_argument(
        "--inventory",
        default=os.environ.get(
            "CIS_INVENTORY", str(Path.home() / ".config/cis-lab/inventory.yml")
        ),
    )
    audit.add_argument(
        "--policy",
        default=os.environ.get(
            "CIS_POLICY", str(Path.home() / ".config/cis-lab/policy.yml")
        ),
    )
    audit.add_argument("--credentials-file", default=os.environ.get("CIS_CREDENTIALS"))
    audit.add_argument("--become", action="store_true")
    audit.add_argument("--ssh-config")
    audit.add_argument(
        "--limit", help="Selected nodes. A partial run is clearly marked in metadata"
    )
    audit.add_argument("--fixture", help="Explicit cis-observations-v2 JSON, no SSH")
    audit.add_argument("--timeout", type=int, default=120)
    audit.add_argument("--out", required=True)
    audit.add_argument("--color", choices=["auto", "always", "never"], default="auto")
    from cis_lab.review import default_review_file

    audit.add_argument(
        "--review-file",
        default=default_review_file(),
        help="Reusable private Manual YAML, refreshed with the new audit evidence",
    )
    audit.add_argument(
        "--confirm-manual",
        action="store_true",
        help="Confirm saved Manual answers before collecting the next audit",
    )
    audit.add_argument(
        "--valid-hours",
        type=int,
        default=24,
        help="Validity of newly confirmed Manual decisions, 1..168 hours (default 24)",
    )
    preflight = subs.add_parser(
        "preflight", help="Read-only SSH and Cassandra service check, not a CIS verdict"
    )
    for name in (
        "inventory",
        "policy",
        "credentials_file",
        "ssh_config",
        "become",
        "timeout",
        "limit",
    ):
        action = next(a for a in audit._actions if a.dest == name)
        options = {"default": action.default, "dest": name}
        if name == "become":
            options["action"] = "store_true"
        elif name == "timeout":
            options["type"] = int
        preflight.add_argument(*action.option_strings, **options)
    preflight.add_argument("--out", required=True)
    report = subs.add_parser("report")
    report.add_argument("--input", required=True)
    destination = report.add_mutually_exclusive_group(required=True)
    destination.add_argument("--out")
    destination.add_argument("--terminal", action="store_true")
    report.add_argument("--color", choices=["auto", "always", "never"], default="auto")
    review = subs.add_parser("review")
    review.add_argument("--input", required=True)
    review.add_argument("--control", required=True)
    review.add_argument("--target", required=True)
    review.add_argument("--decision", choices=["PASS", "FAIL"], required=True)
    review.add_argument("--reason", required=True)
    review.add_argument("--reviewer")
    review.add_argument(
        "--answers",
        required=True,
        help="Private JSON object with a true/false answer for each checklist ID",
    )
    review.add_argument(
        "--confirm",
        action="store_true",
        help="Explicit reviewer assertion, recorded with operating-system identity",
    )
    final = subs.add_parser("finalize")
    final.add_argument("--input", required=True)
    final.add_argument(
        "--out", help="New directory for another immutable review summary"
    )
    manual = subs.add_parser("review-manual", help="Read the reusable Manual YAML")
    manual.add_argument("--file", default=default_review_file())
    manual.add_argument("--confirm", action="store_true")
    manual.add_argument("--out", help="Optional new directory for the final report")
    manual.add_argument("--color", choices=["auto", "always", "never"], default="auto")
    manual.add_argument(
        "--valid-hours",
        type=int,
        default=24,
        help="Reuse confirmed Manual decisions for 1..168 hours from the audit (default 24)",
    )
    reset = subs.add_parser(
        "review-reset", help="Revoke saved Manual approvals for future audits"
    )
    reset.add_argument("--file", default=default_review_file())
    show_plan = subs.add_parser(
        "show-plan", help="Concise plan, without internal snapshots"
    )
    show_plan.add_argument("--plan", required=True)
    show_plan.add_argument(
        "--details", action="store_true", help="Explicit full stored plan"
    )
    catalogue = subs.add_parser("list")
    explain = subs.add_parser("explain")
    explain.add_argument("control")
    for name in ("plan", "fault-plan"):
        child = subs.add_parser(name)
        child.add_argument(
            "--input", required=True, help="Audit directory or remediation-input.json"
        )
        child.add_argument("--out", required=True)
        child.add_argument("--control", "--controls", dest="controls")
        child.add_argument("--targets", help="Comma-separated node names")
        child.add_argument(
            "--credentials-file", default=os.environ.get("CIS_CREDENTIALS")
        )
        child.add_argument("--become", action="store_true")
        child.add_argument("--ssh-config")
        child.add_argument("--ttl", type=int, default=300)
        child.add_argument(
            "--remediation-inputs",
            help="Private mode-0600 inputs, artifact references and named secrets",
        )
    child = subs.add_parser("apply")
    child.add_argument("--plan", required=True)
    child.add_argument("--out", required=True)
    child.add_argument("--credentials-file", default=os.environ.get("CIS_CREDENTIALS"))
    child.add_argument("--become", action="store_true")
    child.add_argument("--ssh-config")
    child.add_argument("--approval")
    child.add_argument("--signature")
    child.add_argument("--allowed-signers")
    child.add_argument(
        "--remediation-inputs",
        help="Same private inputs file used to generate the plan",
    )
    child.add_argument(
        "--next-credentials-file",
        help="New private credentials output outside the repository for administrator handoff",
    )
    recover = subs.add_parser("recover")
    recover.add_argument("--plan", required=True)
    recover.add_argument("--receipt", required=True)
    recover.add_argument("--target", required=True)
    recover.add_argument("--out", required=True)
    recover.add_argument(
        "--credentials-file", default=os.environ.get("CIS_CREDENTIALS")
    )
    recover.add_argument("--become", action="store_true")
    recover.add_argument("--ssh-config")
    approval = subs.add_parser("approval-template")
    approval.add_argument("--plan", required=True)
    approval.add_argument("--out", required=True)
    status = subs.add_parser(
        "status", help="Read sanitized general-remediation journals from a receipt"
    )
    status.add_argument("--plan", required=True)
    status.add_argument("--receipt", required=True)
    status.add_argument("--credentials-file", default=os.environ.get("CIS_CREDENTIALS"))
    status.add_argument("--become", action="store_true")
    status.add_argument("--ssh-config")
    args = parser.parse_args(argv)
    try:
        if args.command == "preflight":
            from cis_lab.preflight import run

            return run(args)
        if args.command == "audit":
            if args.timeout <= 0:
                raise ValueError("Timeout must be positive")
            if args.all and args.limit:
                raise ValueError("--all requires the complete inventory")
            from cis_lab.runner import audit as run

            return run(args)
        if args.command == "report":
            rows = json.loads(Path(args.input).read_text(encoding="utf-8"))
            from cis_lab.validation import validate_results

            rows = validate_results(rows)
            if args.terminal:
                from cis_lab.presentation import print_terminal_report

                print_terminal_report(
                    rows, color=args.color, stored=True, out=args.input
                )
            else:
                from cis_lab.report import generate_html_report, generate_pdf_report

                if Path(args.out).suffix.lower() == ".pdf":
                    generate_pdf_report(rows, args.out, source_path=args.input)
                else:
                    generate_html_report(rows, args.out)
            return 0
        if args.command == "review":
            from cis_lab.review import record_review

            answers = json.loads(Path(args.answers).read_text(encoding="utf-8"))
            print(
                record_review(
                    args.input,
                    args.control,
                    args.target,
                    args.decision,
                    args.reason,
                    reviewer=args.reviewer,
                    confirm=args.confirm,
                    answers=answers,
                )
            )
            return 0
        if args.command == "finalize":
            from cis_lab.review import finalize

            print(finalize(args.input, args.out))
            return 0
        if args.command == "review-manual":
            from cis_lab.review import submit_workspace
            from cis_lab.presentation import print_terminal_report
            from cis_lab.runner import exit_status

            result = submit_workspace(
                args.file,
                confirm=args.confirm,
                output_dir=args.out,
                valid_hours=args.valid_hours,
            )
            rows = json.loads(result.read_text(encoding="utf-8"))
            print_terminal_report(rows, color=args.color, stored=True, out=str(result))
            print(
                "Xác nhận mới có hiệu lực tối đa",
                args.valid_hours,
                "giờ từ lúc thu thập. Kế thừa không tự gia hạn.",
            )
            return exit_status(rows)
        if args.command == "review-reset":
            from cis_lab.review import validate_review_file
            from cis_lab.review_reuse import reset

            reset(validate_review_file(args.file))
            print(
                "Đã thu hồi xác nhận Manual lưu cho lần audit kế tiếp. Báo cáo cũ được giữ nguyên."
            )
            return 0
        if args.command == "show-plan":
            from cis_lab.validation import validate_document
            from cis_lab.presentation import print_plan_summary

            value = json.loads(Path(args.plan).read_text(encoding="utf-8"))
            validate_document(value, "plan-v2")
            if args.details:
                from cis_lab.redaction import redact

                print(json.dumps(redact(value), ensure_ascii=False, indent=2))
            else:
                print_plan_summary(value, args.plan)
            return 0
        if args.command == "list":
            for control in CONTROLS.values():
                remed = control.implementation("remediation").CAPABILITY["supported"]
                fault = control.implementation("fault").CAPABILITY["supported"]
                print(
                    control.id,
                    control.assessment,
                    control.module,
                    control.scope,
                    "remediation=" + str(remed),
                    "fault=" + str(fault),
                )
            return 0
        if args.command == "explain":
            c = CONTROLS[args.control]
            folder = Path(__file__).resolve().parents[1] / c.package.replace(".", "/")
            print((folder / "EXPLAIN.md").read_text(encoding="utf-8"))
            return 0
        if args.command in {"plan", "fault-plan"}:
            from cis_lab.planning import build_plan

            value = build_plan(
                args.input,
                args.out,
                kind="fault" if args.command == "fault-plan" else "remediation",
                controls=args.controls,
                targets=args.targets,
                credentials_file=args.credentials_file,
                become=args.become,
                ssh_config=args.ssh_config,
                ttl=args.ttl,
                remediation_inputs=args.remediation_inputs,
            )
            from cis_lab.presentation import print_plan_summary

            print_plan_summary(value, args.out)
            if value.get("blocked"):
                return 3
            else:
                return 0
        if args.command == "approval-template":
            from cis_lab.authorization import template as approval_template
            from cis_lab.inputs import write_json

            write_json(args.out, approval_template(Path(args.plan).read_bytes()))
            return 0
        if args.command == "apply":
            from cis_lab.executor import apply

            receipt = apply(
                args.plan,
                out=args.out,
                credentials_file=args.credentials_file,
                become=args.become,
                ssh_config=args.ssh_config,
                approval=args.approval,
                signature=args.signature,
                allowed_signers=args.allowed_signers,
                remediation_inputs=args.remediation_inputs,
                next_credentials_file=args.next_credentials_file,
            )
            print("Đã thực hiện kế hoạch. Hoàn tất:", receipt["complete"])
            print("Hồ sơ thực thi:", args.out)
            print("Chạy audit mới để kiểm chứng. Kết quả audit cũ được giữ nguyên.")
            return 0
        if args.command == "recover":
            from cis_lab.executor import recover

            recover(
                args.plan,
                args.receipt,
                args.target,
                out=args.out,
                credentials_file=args.credentials_file,
                become=args.become,
                ssh_config=args.ssh_config,
            )
            print("Đã ghi nhận phục hồi khẩn cấp. Chạy audit mới.")
            return 0
        if args.command == "status":
            from cis_lab.executor import status

            print(
                json.dumps(
                    status(
                        args.plan,
                        args.receipt,
                        credentials_file=args.credentials_file,
                        become=args.become,
                        ssh_config=args.ssh_config,
                    ),
                    ensure_ascii=False,
                )
            )
            return 0
    except InputError as error:
        print("CIS-LAB: " + str(error), file=sys.stderr)
        return 2
    except Exception as error:
        # Do not expose raw node, YAML, CQL or credential errors.
        print(
            "CIS-LAB ERROR: "
            + type(error).__name__
            + ". Kiểm tra đầu vào, bằng chứng và hồ sơ kế hoạch. Không tự đổi trạng thái để tiếp tục.",
            file=sys.stderr,
        )
        return 2
