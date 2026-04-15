#!/usr/bin/env python3
"""
Generate *_ai_result.json files from *_analysis_bundle.json using the same
normalization path as jira_rr_workflow_gui (normalize_analysis_payload).

Usage:
  python bulk_refresh_ai_results_from_bundles.py [issue_key ...]
  (no args: all *_analysis_bundle.json in AI analysis and Results)
"""

from __future__ import annotations

import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from jira_rr_workflow_gui import (  # noqa: E402
    infer_category_from_text,
    infer_security_subtype_from_text,
    normalize_analysis_payload,
)

OUT_SUBDIR = os.path.join(".cursor", "generated", "AI analysis and Results")


def _truncate(s: str, n: int) -> str:
    s = (s or "").replace("\r\n", "\n").strip()
    if len(s) <= n:
        return s
    return s[: n - 3] + "..."


def proof_points_to_strings(bundle: dict, limit: int = 18) -> list[str]:
    out: list[str] = []
    dcpp = bundle.get("deep_code_path_proof")
    if isinstance(dcpp, dict):
        for pt in (dcpp.get("proof_points") or [])[:limit]:
            if not isinstance(pt, dict):
                continue
            f = pt.get("file", "")
            line = pt.get("line", "")
            snip = _truncate(str(pt.get("snippet") or ""), 220)
            out.append(f"{f}:{line} — {snip}")
    return out


def build_draft_payload(bundle: dict) -> dict:
    summary = str(bundle.get("summary") or "")
    desc = str(bundle.get("description") or "")
    status = str(bundle.get("status") or "")
    assignee = str(bundle.get("assignee") or "").strip() or None
    state = status.strip() or None
    components = [str(c) for c in (bundle.get("components") or []) if str(c).strip()]

    merged = f"{summary}\n{desc}"
    category = infer_category_from_text(summary, desc, merged)
    if category == "security":
        subtype = infer_security_subtype_from_text(summary, desc, merged)
    else:
        subtype = None

    desc_short = _truncate(desc, 900)

    comment_parts = [
        f"Issue {bundle.get('issue_key', '')}: {summary}".strip(),
        f"Current Jira status in bundle: {status}.",
    ]
    if desc_short:
        comment_parts.append(f"Description excerpt: {desc_short}")

    comments = bundle.get("comments") or []
    if isinstance(comments, list) and comments:
        last = comments[-1]
        if isinstance(last, dict):
            b = _truncate(str(last.get("body") or ""), 400)
            if b:
                comment_parts.append(f"Latest comment ({last.get('author', '')}): {b}")

    comment = " ".join(comment_parts)
    comment = _truncate(comment, 12000)

    evidence: list[str] = []
    for att in (bundle.get("attachment_manifest") or [])[:10]:
        if isinstance(att, dict) and att.get("filename"):
            evidence.append(f"Attachment: {att['filename']}")

    proof_strings = proof_points_to_strings(bundle)

    technical_analysis = {
        "category": category,
        "security_subtype": subtype,
        "evidence_availability": "partially_available",
        "affected_components": [],
        "verdict": "issue_confirmed",
        "comment": comment,
        "proposes_code_change": False,
        "recommend_assign_back_to_reporter": False,
        "recommended_state": None,
        "security_recommendations": {
            "keep_assignee_unchanged": False,
            "route_to_platform_team": False,
            "recommend_component_change": False,
            "eol_route_team": None,
        },
        "evidence": evidence,
        "code_path_proof": proof_strings,
    }

    return {
        "data_analysis": {
            "assignee": assignee,
            "state": state,
            "suggested_components": components,
            "apply_updates": {
                "update_assignee": False,
                "update_state": False,
                "update_suggested_components": False,
            },
        },
        "technical_analysis": technical_analysis,
        "current_vs_proposed_changes": {
            "current_code": "",
            "proposed_code": "",
        },
    }


def main() -> int:
    base = os.path.join(REPO_ROOT, OUT_SUBDIR)
    if len(sys.argv) > 1:
        keys = [k.strip() for k in sys.argv[1:] if k.strip()]
    else:
        keys = []
        for name in os.listdir(base):
            if name.endswith("_analysis_bundle.json"):
                keys.append(name.replace("_analysis_bundle.json", ""))
        keys.sort()

    if not keys:
        print("No issue keys to process.", file=sys.stderr)
        return 1

    ok = 0
    for key in keys:
        bundle_path = os.path.join(base, f"{key}_analysis_bundle.json")
        out_path = os.path.join(base, f"{key}_ai_result.json")
        if not os.path.isfile(bundle_path):
            print(f"SKIP (no bundle): {bundle_path}", file=sys.stderr)
            continue
        with open(bundle_path, "r", encoding="utf-8") as fp:
            bundle = json.load(fp)
        draft = build_draft_payload(bundle)
        summary = str(bundle.get("summary") or "")
        desc = str(bundle.get("description") or "")
        payload = normalize_analysis_payload(draft, issue_summary=summary, issue_description=desc)
        with open(out_path, "w", encoding="utf-8") as fp:
            json.dump(payload, fp, indent=2, ensure_ascii=False)
            fp.write("\n")
        print(out_path)
        ok += 1
    print(f"Wrote {ok} file(s).", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
