"""Read-only connection/service diagnostics, separate from CIS assessment."""

from pathlib import Path
from config.render import load_mapping
from cis_lab.inputs import nodes_from_inventory, load_credentials, write_json
from cis_lab.transport import SSHTransport


# Kiểm tra kết nối và dịch vụ, không kết luận tuân thủ CIS.
def run(args):
    if args.timeout <= 0:
        raise ValueError("Timeout must be positive")
    if Path(args.out).exists():
        raise ValueError("Use a new preflight output")
    _, nodes, complete = nodes_from_inventory(args.inventory, args.limit)
    platform = load_mapping(args.policy).get("platform", {})
    transport = SSHTransport(
        nodes,
        credentials=load_credentials(args.credentials_file),
        become=args.become,
        ssh_config=args.ssh_config,
        timeout=args.timeout,
        service_user=platform.get("dedicated_user", "cassandra"),
        service_group=platform.get("dedicated_group", "cassandra"),
    )
    results = {}
    for target in nodes:
        try:
            result = transport.request(target, operation="preflight")
            results[target] = {
                "connected": True,
                "service_active": result["service"]["active"],
                "metadata": result["metadata"],
            }
        except Exception:
            results[target] = {
                "connected": False,
                "error": "SSH_OR_NODE_PREFLIGHT_FAILED",
            }
        print(target, "READY" if results[target].get("service_active") else "ERROR")
    write_json(
        args.out,
        {
            "schema_version": "2.0",
            "purpose": "preflight, not CIS assessment",
            "complete_inventory": complete,
            "nodes": results,
        },
    )
    if all((v.get("service_active") for v in results.values())):
        return 0
    else:
        return 2
