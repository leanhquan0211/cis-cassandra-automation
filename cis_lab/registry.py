"""The single catalogue of the twenty benchmark controls."""

from dataclasses import dataclass
from importlib import import_module


@dataclass(frozen=True)
class Control:
    id: str
    module: str
    owner: str
    assessment: str
    scope: str
    page: int

    @property
    # Đổi mã CIS thành đường dẫn package của tiêu chí.
    def package(self):
        return "controls.cis_" + self.id.replace(".", "_")

    # Nạp module audit, remediation hoặc fault của đúng tiêu chí.
    def implementation(self, purpose="audit"):
        return import_module(self.package + "." + purpose)


_GROUPS = {
    "platform": (
        "TV1",
        [
            ("1.1", "M", 16),
            ("1.2", "A", 18),
            ("1.3", "A", 20),
            ("1.4", "A", 22),
            ("1.5", "A", 24),
            ("1.6", "M", 26),
            ("3.4", "A", 40),
        ],
    ),
    "auth": (
        "TV2",
        [("2.1", "A", 29), ("2.2", "A", 31), ("3.1", "A", 34), ("3.2", "A", 36)],
    ),
    "access": (
        "TV3",
        [
            ("3.3", "M", 38),
            ("3.5", "M", 42),
            ("3.6", "M", 44),
            ("3.7", "M", 46),
            ("3.8", "M", 48),
        ],
    ),
    "observability_tls": (
        "TV4",
        [("4.1", "A", 51), ("4.2", "M", 53), ("5.1", "A", 56), ("5.2", "A", 58)],
    ),
}
CLUSTER = frozenset({"3.3", "3.6", "3.7", "3.8", "5.1"})
CONTROLS = {
    cid: Control(
        cid, module, owner, assessment, "cluster" if cid in CLUSTER else "node", page
    )
    for module, (owner, items) in _GROUPS.items()
    for cid, assessment, page in items
}
MODULES = tuple(_GROUPS)


# Chọn tiêu chí theo mã hoặc module, từ chối mục lạ và trùng.
def select(*, controls=None, modules=None):
    if controls and modules:
        raise ValueError("Select controls or modules, not both")
    if controls:
        if isinstance(controls, str):
            chosen = controls.split(",")
        else:
            chosen = controls
        if (
            not chosen
            or any(cid not in CONTROLS for cid in chosen)
            or len(set(chosen)) != len(chosen)
        ):
            raise ValueError("Unknown or duplicate control")
        return [CONTROLS[cid] for cid in chosen]
    if isinstance(modules, str):
        chosen = modules.split(",")
    else:
        chosen = modules or MODULES
    if (
        not chosen
        or len(chosen) != len(set(chosen))
        or any(module not in MODULES for module in chosen)
    ):
        raise ValueError("Unknown module")
    return [control for control in CONTROLS.values() if control.module in chosen]
