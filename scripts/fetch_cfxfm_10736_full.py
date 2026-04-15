#!/usr/bin/env python3
"""Fetch full Jira issue details and include R&R component compliance checks."""
import os
import sys
import json
import argparse

try:
    from jira import JIRA
except ImportError:
    print("Install the jira package: pip install jira", file=sys.stderr)
    sys.exit(1)

try:
    from rr_components import validate_suggested_components
except ImportError:
    validate_suggested_components = None

try:
    from rr_jira_users import resolve_assignee_from_fields
except ImportError:
    resolve_assignee_from_fields = None

JIRA_SERVER = "https://jiradc2.ext.net.nokia.com/"
OUT_DIR     = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "generated")


def get_credentials():
    user  = os.environ.get("JIRA_USER")
    token = os.environ.get("JIRA_TOKEN")
    if user and token:
        return user.strip(), token.strip()
    creds_file = os.environ.get("JIRA_CREDENTIALS_FILE", "JiraAccess.txt")
    if not os.path.isfile(creds_file):
        print(f"Error: set JIRA_USER+JIRA_TOKEN or create '{creds_file}'", file=sys.stderr)
        sys.exit(1)
    with open(creds_file) as f:
        lines = [l.strip() for l in f if l.strip()]
    return lines[0], lines[1]


def safe(val, attr=None):
    if val is None:
        return None
    if attr:
        return getattr(val, attr, None)
    return val


def parse_args():
    parser = argparse.ArgumentParser(
        description="Fetch full Jira issue details and run R&R component checks."
    )
    parser.add_argument(
        "--issue-key",
        default=os.environ.get("JIRA_ISSUE_KEY", "CFXFM-10736"),
        help="Jira issue key (default: env JIRA_ISSUE_KEY or CFXFM-10736)",
    )
    parser.add_argument(
        "--suggested-components",
        default="",
        help="Comma-separated suggested components to validate against R&R_Components cache",
    )
    return parser.parse_args()


def parse_component_list(raw: str) -> list:
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def build_component_compliance(issue_components: list, suggested_components: list) -> dict:
    compliance = {
        "rule_enabled": validate_suggested_components is not None,
        "rule_name": "Suggested components must exist in R&R_Components cache",
        "issue_components": {
            "valid": [],
            "invalid": [],
            "all_valid": None,
        },
        "suggested_components": {
            "input": suggested_components,
            "valid": [],
            "invalid": [],
            "all_valid": None,
        },
    }

    if validate_suggested_components is None:
        return compliance

    issue_result = validate_suggested_components(issue_components)
    suggested_result = validate_suggested_components(suggested_components)

    compliance["issue_components"] = issue_result
    compliance["suggested_components"]["valid"] = suggested_result["valid"]
    compliance["suggested_components"]["invalid"] = suggested_result["invalid"]
    compliance["suggested_components"]["all_valid"] = suggested_result["all_valid"]
    return compliance


def build_rr_team_assignment_check(issue, component_compliance: dict) -> dict:
    assignee_obj = issue.fields.assignee if hasattr(issue.fields, "assignee") else None
    assignee_display = getattr(assignee_obj, "displayName", None) if assignee_obj else None
    assignee_name = getattr(assignee_obj, "name", None) if assignee_obj else None
    assignee_key = getattr(assignee_obj, "key", None) if assignee_obj else None
    assignee_email = getattr(assignee_obj, "emailAddress", None) if assignee_obj else None

    rr_issue_components = component_compliance.get("issue_components", {}).get("valid", [])
    has_rr_component = len(rr_issue_components) > 0

    resolved_user = None
    is_rr_member = None
    if resolve_assignee_from_fields is not None:
        resolved_user = resolve_assignee_from_fields(assignee_obj)
        is_rr_member = resolved_user is not None

    prompt_required = bool(has_rr_component and (is_rr_member is False or assignee_obj is None))
    prompt_text = None
    if prompt_required:
        prompt_text = (
            "Component is in R&R_Components but assignee is not in R&R team. "
            "Please confirm whom this Jira should be assigned to."
        )

    return {
        "rule_enabled": resolve_assignee_from_fields is not None,
        "rule_name": "If component is in R&R_Components, assignee should be in R&R team",
        "has_rr_component": has_rr_component,
        "rr_components_on_issue": rr_issue_components,
        "current_assignee": {
            "display_name": assignee_display,
            "username": assignee_name,
            "user_key": assignee_key,
            "email": assignee_email,
        },
        "resolved_rr_team_user": resolved_user,
        "is_assignee_in_rr_team": is_rr_member,
        "assignment_prompt_required": prompt_required,
        "assignment_prompt": prompt_text,
    }


def main():
    args = parse_args()
    issue_key = args.issue_key.strip().upper()
    suggested_components = parse_component_list(args.suggested_components)

    user, token = get_credentials()
    jira = JIRA(server=JIRA_SERVER, token_auth=token)

    issue = jira.issue(issue_key, expand="renderedFields,names,changelog")
    f     = issue.fields

    # ── collect all comments ──────────────────────────────────────────────────
    comments = jira.comments(issue)
    comment_list = []
    for c in comments:
        comment_list.append({
            "author":  safe(c.author, "displayName"),
            "created": str(c.created)[:19],
            "updated": str(c.updated)[:19],
            "body":    c.body or "",
        })

    # ── collect changelog ─────────────────────────────────────────────────────
    history_list = []
    if hasattr(issue, "changelog"):
        for h in issue.changelog.histories:
            for item in h.items:
                history_list.append({
                    "author":  safe(h.author, "displayName"),
                    "created": str(h.created)[:19],
                    "field":   item.field,
                    "from":    item.fromString,
                    "to":      item.toString,
                })

    # ── issue links ───────────────────────────────────────────────────────────
    links = []
    for link in (f.issuelinks or []):
        lt      = getattr(link, "type", None)
        inward  = getattr(link, "inwardIssue",  None)
        outward = getattr(link, "outwardIssue", None)
        links.append({
            "type":        safe(lt, "name"),
            "inward_key":  safe(inward,  "key"),
            "outward_key": safe(outward, "key"),
        })

    issue_components = [c.name for c in (f.components or [])]
    component_compliance = build_component_compliance(issue_components, suggested_components)
    rr_team_assignment_check = build_rr_team_assignment_check(issue, component_compliance)

    data = {
        "key":         issue.key,
        "summary":     f.summary,
        "type":        safe(f.issuetype, "name"),
        "status":      safe(f.status,    "name"),
        "priority":    safe(f.priority,  "name"),
        "resolution":  safe(f.resolution, "name") if f.resolution else None,
        "project":     safe(f.project,   "key"),
        "reporter":    safe(f.reporter,  "displayName"),
        "assignee":    safe(f.assignee,  "displayName"),
        "created":     str(f.created)[:19] if f.created else None,
        "updated":     str(f.updated)[:19] if f.updated else None,
        "components":  issue_components,
        "labels":      list(f.labels or []),
        "fix_versions":[v.name for v in (f.fixVersions or [])],
        "description": f.description or "",
        "links":       links,
        "comments":    comment_list,
        "changelog":   history_list,
        "component_compliance": component_compliance,
        "rr_team_assignment_check": rr_team_assignment_check,
    }

    # ── print full description ────────────────────────────────────────────────
    print(f"{'='*70}")
    print(f"  {issue.key}  —  {f.summary}")
    print(f"{'='*70}")
    print(f"  Status   : {data['status']}")
    print(f"  Priority : {data['priority']}")
    print(f"  Assignee : {data['assignee']}")
    print(f"  Reporter : {data['reporter']}")
    print(f"  Component: {', '.join(data['components']) or '(none)'}")
    print(f"\n--- COMPONENT COMPLIANCE ---")
    if not component_compliance["rule_enabled"]:
        print("  Rule unavailable: rr_components.py could not be imported")
    else:
        issue_check = component_compliance["issue_components"]
        print(
            f"  Jira Components: valid={len(issue_check['valid'])} "
            f"invalid={len(issue_check['invalid'])} all_valid={issue_check['all_valid']}"
        )
        if issue_check["invalid"]:
            print("  Jira Components not in R&R_Components:")
            for name in issue_check["invalid"]:
                print(f"    - {name}")

        suggest_check = component_compliance["suggested_components"]
        print(
            f"  Suggested Components: valid={len(suggest_check['valid'])} "
            f"invalid={len(suggest_check['invalid'])} all_valid={suggest_check['all_valid']}"
        )
        if suggest_check["input"]:
            print(f"  Suggested input: {', '.join(suggest_check['input'])}")
        if suggest_check["invalid"]:
            print("  Suggested components not in R&R_Components:")
            for name in suggest_check["invalid"]:
                print(f"    - {name}")

    print(f"\n--- R&R TEAM ASSIGNMENT RULE ---")
    if not rr_team_assignment_check["rule_enabled"]:
        print("  Rule unavailable: rr_jira_users.py could not be imported")
    else:
        print(f"  Has R&R component on issue: {rr_team_assignment_check['has_rr_component']}")
        print(f"  Assignee in R&R team: {rr_team_assignment_check['is_assignee_in_rr_team']}")
        if rr_team_assignment_check["assignment_prompt_required"]:
            print("  ACTION REQUIRED:")
            print(f"  {rr_team_assignment_check['assignment_prompt']}")
    print(f"\n--- DESCRIPTION (full) ---")
    print(data["description"] or "(none)")

    print(f"\n--- COMMENTS ({len(comment_list)}) ---")
    for c in comment_list:
        print(f"\n[{c['created']}] {c['author']}:")
        print(c["body"])

    print(f"\n--- CHANGELOG ({len(history_list)} entries) ---")
    for h in history_list:
                print(f"  [{h['created']}] {h['author']}: {h['field']}  '{h['from']}' -> '{h['to']}'")

    print(f"\n--- LINKS ({len(links)}) ---")
    for lk in links:
        print(f"  {lk['type']}  inward={lk['inward_key']}  outward={lk['outward_key']}")

    # ── save JSON ─────────────────────────────────────────────────────────────
    os.makedirs(OUT_DIR, exist_ok=True)
    out_path = os.path.join(OUT_DIR, f"{issue_key}.json")
    with open(out_path, "w", encoding="utf-8") as fp:
        json.dump(data, fp, indent=2, ensure_ascii=False)
    print(f"\n[Saved to {out_path}]")


if __name__ == "__main__":
    main()
