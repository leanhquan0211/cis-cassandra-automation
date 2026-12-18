"""Executes a verified source bundle on a node. Credentials travel via stdin."""

import importlib
import json
import sys


# Định tuyến yêu cầu node tới collector hoặc engine thay đổi.
def run(request):
    from cis_lab.collection import NodeContext

    context = NodeContext(request)
    if request.get("operation") in {
        "inspect-cql-fault",
        "execute-cql-fault",
        "status-cql-fault",
        "recover-cql-fault",
    }:
        from cis_lab.fault_cql import dispatch

        return dispatch(request, context)
    if request.get("operation") in {
        "inspect-general",
        "execute-general",
        "status-general",
    }:
        from cis_lab.remediation_runtime import dispatch

        return dispatch(request, context)
    if request.get("operation") == "preflight":
        return {"service": context.fact("service"), "metadata": context.metadata()}
    if request.get("operation", "collect") != "collect":
        from cis_lab.node_mutations import dispatch

        return dispatch(request, context)
    observations = {}
    for cid in request["controls"]:
        try:
            module = importlib.import_module(
                "controls.cis_" + cid.replace(".", "_") + ".audit"
            )
            data = module.collect(context)
            context.cache["control:" + cid] = data
            observations[cid] = {"ok": True, "data": data}
        except Exception as error:
            observations[cid] = {"ok": False, "error": type(error).__name__}
    return {"observations": observations, "metadata": context.metadata()}


if __name__ == "__main__":
    try:
        result = run(json.load(sys.stdin))
        print(json.dumps({"ok": True, "data": result}, default=str))
    except Exception as error:
        print(json.dumps({"ok": False, "error": type(error).__name__}))
        sys.exit(1)
