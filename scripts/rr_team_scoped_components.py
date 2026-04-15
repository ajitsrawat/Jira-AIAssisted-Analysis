"""
R&R *team product* components — subset of rr_components.RR_COMPONENTS.

RR_COMPONENTS (from Jira refresh) is the union of every component on issues in
filter R&R_Components. That union includes BASE, Microcfx, DOC, etc.

This module defines which of those names count as R&R portfolio for repo
mapping and Excel: CFX product-line names plus a small IMS adjacency set.

Adjust _RR_TEAM_EXTRA_EXACT if your team owns additional non-CFX components.
"""

from __future__ import annotations

from rr_components import RR_COMPONENTS, RR_COMPONENT_COUNTS

# Exact Jira component names that are R&R scope but not "CFX -" / "CFX-" prefixed.
_RR_TEAM_EXTRA_EXACT = frozenset(
    {
        "ICM",
        "KPP",
        "Kafka",
        "DBM",
        "DBSH",
    }
)


def is_rr_team_scoped_component(name: str) -> bool:
    """True for CFX product-line components plus _RR_TEAM_EXTRA_EXACT."""
    n = (name or "").strip()
    if not n:
        return False
    if n in _RR_TEAM_EXTRA_EXACT:
        return True
    if len(n) < 5 or not n.upper().startswith("CFX"):
        return False
    sep = n[3]
    if sep in "-\u2013":
        return True
    if sep == " " and len(n) > 4 and n[4] in "-\u2013":
        return True
    return False


RR_TEAM_SCOPED_COMPONENTS = [c for c in RR_COMPONENTS if is_rr_team_scoped_component(c)]

RR_TEAM_SCOPED_COUNTS = {
    c: RR_COMPONENT_COUNTS[c] for c in RR_TEAM_SCOPED_COMPONENTS if c in RR_COMPONENT_COUNTS
}
