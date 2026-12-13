"""Safety boundaries of the explicit live-lab recipe, without touching VMs."""
import importlib.util
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "bootstrap" / (name + ".py"))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def test_mutating_phase_requires_explicit_execution(tmp_path):
    recipe = module("lab_hardening")
    for phase in ("prepare", "activate", "roles"):
        with pytest.raises(SystemExit) as error:
            recipe.main([phase, "--private-dir", str(tmp_path / "private")])
        assert error.value.code == 2


def test_private_directory_cannot_be_checkout():
    recipe = module("lab_hardening")
    with pytest.raises(SystemExit) as error:
        recipe.main(["prepare", "--execute", "--authorization-reference", "synthetic test only",
                     "--private-dir", str(ROOT / "artifacts" / "secrets")])
    assert error.value.code == 2


def test_changed_plan_rejected_before_network_or_mutation(tmp_path):
    recipe = module("lab_hardening")
    plan = tmp_path / "plan.json"
    plan.write_text('{"plan_id":"changed"}')
    plan.with_name("plan.sha256").write_text("0" * 64)
    with pytest.raises(ValueError, match="Plan changed"):
        recipe.validate_inputs(plan, ROOT / "inventories/azure.yml")


def test_password_cannot_inject_cql():
    node = module("lab_hardening_node")
    for password in ("x'; DROP ROLE lab_dba; --", "short", "a" * 32 + "\n"):
        with pytest.raises(ValueError):
            node.quote_password(password)
    assert node.quote_password("A_b-9" * 8) == "'" + "A_b-9" * 8 + "'"


def test_private_output_refuses_overwrite_and_other_user_read(tmp_path):
    recipe = module("lab_hardening")
    path = tmp_path / "credentials.json"
    recipe.private_write(path, "secret")
    assert path.stat().st_mode & 0o077 == 0
    with pytest.raises(FileExistsError):
        recipe.private_write(path, "replacement")
    assert path.read_text() == "secret"


def test_vendor_admin_is_kept_if_replacement_fails_on_third_endpoint(tmp_path, monkeypatch):
    recipe = module("lab_hardening")
    (tmp_path / "activated.json").write_text("{}")
    (tmp_path / "secrets.json").write_text("{}")
    inventory = {"all": {"vars": {}, "children": {"cassandra_nodes": {
        "hosts": {"node1": {}, "node2": {}, "node3": {}}}}}}
    operation = recipe.Recipe({}, inventory, tmp_path)
    calls = []

    def request(name, action, **kwargs):
        calls.append((name, action))
        if name == "node3" and action == "admin-verify":
            raise RuntimeError("Replacement login not ready")
        return {}

    monkeypatch.setattr(operation, "request", request)
    monkeypatch.setattr(recipe.time, "sleep", lambda _: None)
    with pytest.raises(RuntimeError):
        operation.roles()
    assert ("node1", "admin-verify") in calls and ("node2", "admin-verify") in calls
    assert all(action not in ("vendor-disable", "roles-create") for _, action in calls)
