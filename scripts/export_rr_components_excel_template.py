#!/usr/bin/env python3
"""
Export R&R *team-scoped* component list to Excel (Suggested repo column).

Uses RR_TEAM_SCOPED_COMPONENTS from rr_components.py — not the full union of
every Jira component seen on R&R_Components filter issues (see module doc).

Output: .cursor/generated/RR_components_suggested_repo_template.xlsx

Usage:
  python export_rr_components_excel_template.py
  python export_rr_components_excel_template.py --full-filter-union
"""

from __future__ import annotations

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from rr_components import FETCHED_ON, FILTER_NAME, RR_COMPONENTS, RR_COMPONENT_COUNTS  # noqa: E402
from rr_team_scoped_components import RR_TEAM_SCOPED_COMPONENTS, RR_TEAM_SCOPED_COUNTS  # noqa: E402

try:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter
except ImportError:
    print("Install: pip install openpyxl", file=sys.stderr)
    raise SystemExit(1)

OUT_DIR = os.path.join(REPO_ROOT, ".cursor", "generated")
OUT_NAME = "RR_components_suggested_repo_template.xlsx"


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Export R&R component → repo Excel template.")
    parser.add_argument(
        "--full-filter-union",
        action="store_true",
        help="Export every distinct component on R&R_Components filter issues (109+), not only R&R team-scoped CFX/IMS list.",
    )
    args = parser.parse_args()

    if args.full_filter_union:
        components = list(RR_COMPONENTS)
        counts = RR_COMPONENT_COUNTS
        scope_label = "full filter union (all components seen on those issues)"
    else:
        components = list(RR_TEAM_SCOPED_COMPONENTS)
        counts = RR_TEAM_SCOPED_COUNTS
        scope_label = "R&R team-scoped (CFX product line + ICM, KPP, Kafka, DBM, DBSH)"

    os.makedirs(OUT_DIR, exist_ok=True)
    out_path = os.path.join(OUT_DIR, OUT_NAME)

    wb = Workbook()
    ws = wb.active
    ws.title = "R&R Components"

    headers = ["#", "R&R Component", "Issue count (sample)", "Suggested repo (fill in)"]
    ws.append(headers)
    for col, h in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col)
        cell.font = Font(bold=True)
        cell.alignment = Alignment(wrap_text=True, vertical="top")

    for idx, name in enumerate(components, start=1):
        count = counts.get(name, "")
        ws.append([idx, name, count, ""])

    ws.column_dimensions["A"].width = 6
    ws.column_dimensions["B"].width = 48
    ws.column_dimensions["C"].width = 22
    ws.column_dimensions["D"].width = 56

    for row in range(2, ws.max_row + 1):
        ws.cell(row=row, column=2).alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(row=row, column=4).alignment = Alignment(wrap_text=True, vertical="top")

    info = wb.create_sheet("Instructions", 0)
    info.merge_cells("A1:D16")
    info["A1"] = (
        f"Jira filter: {FILTER_NAME}\n"
        f"Component list fetched: {FETCHED_ON}\n"
        f"This sheet export: {scope_label}\n"
        f"Rows in table: {len(components)}\n\n"
        "RR_COMPONENTS in rr_components.py is the *union* of every component value on issues in that filter "
        "(includes BASE, Microcfx, DOC, …). For repo mapping, this workbook uses RR_TEAM_SCOPED_COMPONENTS: "
        "CFX - / CFX- / CFX– lines plus ICM, KPP, Kafka, DBM, DBSH.\n\n"
        "Fill column D on sheet 'R&R Components' with suggested repository path(s) or roots under the CSCF repo "
        "for code analysis (e.g. ims_common/icm, or multiple paths separated by semicolons).\n\n"
        "Need the full union list? Run: python export_rr_components_excel_template.py --full-filter-union\n\n"
        "Save this file and share it back to merge into COMPONENT_PATH_HINTS or a new mapping in the workflow."
    )
    info["A1"].alignment = Alignment(wrap_text=True, vertical="top")
    info.column_dimensions["A"].width = 100

    wb.save(out_path)
    print(out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
