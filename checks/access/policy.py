"""Strict YAML loading and policy lifecycle validation; no implicit approval."""
from datetime import date, datetime, timezone
from pathlib import Path
import yaml

from .common import IncompleteObservation

class UniqueLoader(yaml.SafeLoader):
    pass

def _mapping(loader, node, deep=False):
    mapping = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            raise ValueError(f"Duplicate YAML key: {key}")
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping

UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)

def load_yaml(path):
    return parse_yaml(Path(path).read_bytes())

def parse_yaml(content):
    value = yaml.load(content, Loader=UniqueLoader)
    if not isinstance(value, dict):
        raise ValueError("Expected a YAML mapping")
    return value

def policy_problem(policy, now=None):
    now = now or datetime.now(timezone.utc)
    if not isinstance(policy, dict) or policy.get("policy_version") != "1.0":
        return "Missing or unsupported policy version"
    if not isinstance(policy.get("approved_by"), str) or not policy["approved_by"].strip():
        return "Policy has no recorded human approver"
    try:
        approved = datetime.fromisoformat(str(policy["approved_at"]).replace("Z", "+00:00"))
        due = date.fromisoformat(str(policy["review_due"]))
        if approved.tzinfo is None or approved > now:
            return "Policy approval is missing a timezone or is in the future"
        if due < now.date() or due < approved.date():
            return "Policy is expired or has an invalid review deadline"
    except (KeyError, TypeError, ValueError):
        return "Policy approval dates are missing or invalid"
    if not isinstance(policy.get("access"), dict):
        return "Access policy is missing"
    return None


def role_closures(observation):
    if not isinstance(observation, dict) or observation.get("complete") is not True:
        raise IncompleteObservation("Role inventory is not proven complete")
    roles = observation.get("roles")
    if not isinstance(roles, list) or not roles:
        raise IncompleteObservation("Role inventory is empty or malformed")
    by_name = {}
    for role in roles:
        if not isinstance(role, dict) or not isinstance(role.get("role"), str) or not role["role"]:
            raise IncompleteObservation("Malformed role record")
        if role["role"] in by_name:
            raise IncompleteObservation("Duplicate role record")
        if any(type(role.get(k)) is not bool for k in ("is_superuser", "can_login")):
            raise IncompleteObservation("Incomplete role flags")
        if not isinstance(role.get("member_of"), list) or any(not isinstance(v, str) for v in role["member_of"]):
            raise IncompleteObservation("Incomplete role membership")
        by_name[role["role"]] = role
    inherited_by_role = {}
    current_path = set()

    def collect_ancestors(name):
        if name in current_path:
            raise IncompleteObservation("Cycle in observed role graph")
        if name not in by_name:
            raise IncompleteObservation("Membership refers to missing role")
        if name in inherited_by_role:
            return inherited_by_role[name]

        current_path.add(name)
        inherited = {name}
        for parent in by_name[name]["member_of"]:
            inherited.update(collect_ancestors(parent))
        current_path.remove(name)
        inherited_by_role[name] = inherited
        return inherited

    for name in by_name:
        collect_ancestors(name)
    return by_name, inherited_by_role


def approved_roles_by_name(policy):
    approved = policy["access"].get("approved_roles")
    if not isinstance(approved, list) or not approved:
        return None
    output = {}
    for role in approved:
        if not isinstance(role, dict) or not isinstance(role.get("role"), str) or role["role"] in output:
            return None
        if any(type(role.get(k)) is not bool for k in ("is_superuser", "can_login")):
            return None
        if not isinstance(role.get("member_of"), list) or any(not isinstance(n, str) for n in role["member_of"]):
            return None
        if not isinstance(role.get("permissions"), list):
            return None
        for grant in role["permissions"]:
            if not isinstance(grant, dict) or not isinstance(grant.get("permission"), str) or not isinstance(grant.get("resource"), str):
                return None
        output[role["role"]] = role
    if any(parent not in output for role in output.values() for parent in role["member_of"]):
        return None
    try:
        role_closures({"complete": True, "roles": list(output.values())})
    except IncompleteObservation:
        return None
    return output
