#!/usr/bin/env python3
"""Fetch and display details for Jira issue CFXFM-10736."""
import os
import sys

try:
    from jira import JIRA
except ImportError:
    print("Install the jira package: pip install jira", file=sys.stderr)
    sys.exit(1)

JIRA_SERVER = "https://jiradc2.ext.net.nokia.com/"
ISSUE_KEY = "CFXFM-10736"


def get_credentials():
    """Read Jira username and API token from env or JiraAccess.txt."""
    user = os.environ.get("JIRA_USER")
    token = os.environ.get("JIRA_TOKEN")
    if user and token:
        return user.strip(), token.strip()

    creds_file = os.environ.get("JIRA_CREDENTIALS_FILE", "JiraAccess.txt")
    if not os.path.isfile(creds_file):
        print(
            f"Error: Set JIRA_USER + JIRA_TOKEN env vars, "
            f"or create '{creds_file}' with 2 lines: username, api_token",
            file=sys.stderr,
        )
        sys.exit(1)

    with open(creds_file) as f:
        lines = [l.strip() for l in f if l.strip()]
    if len(lines) < 2:
        print(f"Error: '{creds_file}' must have 2 lines: username, api_token", file=sys.stderr)
        sys.exit(1)
    return lines[0], lines[1]


def print_field(label, value, indent=2):
    prefix = " " * indent
    if value is None or value == "":
        print(f"{prefix}{label}: (none)")
    else:
        value_str = str(value)
        if "\n" in value_str:
            print(f"{prefix}{label}:")
            for line in value_str.splitlines():
                print(f"{prefix}  {line}")
        else:
            print(f"{prefix}{label}: {value_str}")


def main():
    user, token = get_credentials()
    print(f"Connecting to {JIRA_SERVER} as {user} ...")
    jira = JIRA(server=JIRA_SERVER, token_auth=token)

    print(f"\nFetching issue {ISSUE_KEY} ...\n")
    try:
        issue = jira.issue(ISSUE_KEY)
    except Exception as e:
        print(f"Error fetching {ISSUE_KEY}: {e}", file=sys.stderr)
        sys.exit(1)

    f = issue.fields

    print(f"{'='*60}")
    print(f"  {issue.key}  —  {f.summary}")
    print(f"{'='*60}")

    print_field("Type",       getattr(f.issuetype, "name", None))
    print_field("Status",     getattr(f.status, "name", None))
    print_field("Priority",   getattr(f.priority, "name", None) if f.priority else None)
    print_field("Resolution", getattr(f.resolution, "name", None) if f.resolution else None)
    print_field("Project",    getattr(f.project, "key", None))
    print_field("Reporter",   getattr(f.reporter, "displayName", None) if f.reporter else None)
    print_field("Assignee",   getattr(f.assignee, "displayName", None) if f.assignee else None)
    print_field("Created",    str(f.created)[:19] if f.created else None)
    print_field("Updated",    str(f.updated)[:19] if f.updated else None)

    # Components & labels
    components = ", ".join(c.name for c in (f.components or []))
    print_field("Components", components or None)
    labels = ", ".join(f.labels) if f.labels else None
    print_field("Labels",     labels)

    # Fix versions
    fix_versions = ", ".join(v.name for v in (f.fixVersions or []))
    print_field("Fix versions", fix_versions or None)

    # Affects versions
    affects = ", ".join(v.name for v in (f.versions or []))
    print_field("Affects versions", affects or None)

    # Parent (Epic / Story hierarchy)
    parent = getattr(f, "parent", None)
    if parent:
        print_field("Parent", f"{parent.key} — {getattr(parent.fields, 'summary', '')[:60]}")

    # Description
    description = f.description or ""
    print(f"\n  Description:")
    if description.strip():
        for line in description.strip().splitlines()[:30]:
            print(f"    {line}")
        if len(description.strip().splitlines()) > 30:
            print("    ... (truncated at 30 lines)")
    else:
        print("    (none)")

    # Issue links
    links = f.issuelinks or []
    if links:
        print(f"\n  Issue Links ({len(links)}):")
        for link in links:
            lt = getattr(link, "type", None)
            type_name = getattr(lt, "name", "?") if lt else "?"
            inward  = getattr(link, "inwardIssue", None)
            outward = getattr(link, "outwardIssue", None)
            if outward:
                key  = getattr(outward, "key", "?")
                summ = getattr(outward.fields, "summary", "")[:50] if outward.fields else ""
                print(f"    [{type_name}] outward → {key}: {summ}")
            if inward:
                key  = getattr(inward, "key", "?")
                summ = getattr(inward.fields, "summary", "")[:50] if inward.fields else ""
                print(f"    [{type_name}] inward  ← {key}: {summ}")

    # Subtasks
    subtasks = getattr(f, "subtasks", []) or []
    if subtasks:
        print(f"\n  Subtasks ({len(subtasks)}):")
        for st in subtasks:
            print(f"    {st.key}: {getattr(st.fields, 'summary', '')[:60]}")

    # Recent comments (up to 5)
    try:
        comments = jira.comments(issue)
        if comments:
            print(f"\n  Comments ({len(comments)} total, showing last 5):")
            for c in comments[-5:]:
                author = getattr(c.author, "displayName", "?") if c.author else "?"
                date   = str(c.created)[:19]
                body   = (c.body or "").strip().splitlines()
                preview = body[0][:100] if body else ""
                print(f"    [{date}] {author}: {preview}")
    except Exception as e:
        print(f"\n  (Could not fetch comments: {e})")

    print(f"\n  URL: {JIRA_SERVER}browse/{issue.key}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
