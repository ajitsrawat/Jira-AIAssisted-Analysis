#!/usr/bin/env python3
"""Resolve Jira filter by name and optionally summarize matching issue components."""
import argparse
import os
import sys
from collections import Counter
from pathlib import Path

from jira import JIRA

SERVER = "https://jiradc2.ext.net.nokia.com/"


def get_credentials():
    user = os.environ.get("JIRA_USER")
    token = os.environ.get("JIRA_TOKEN")
    if user and token:
        return user.strip(), token.strip()

    p = Path(os.environ.get("JIRA_CREDENTIALS_FILE", "JiraAccess.txt"))
    lines = [x.strip() for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    return lines[0], lines[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--filter-name", required=True)
    ap.add_argument("--max-results", type=int, default=300)
    args = ap.parse_args()

    _, token = get_credentials()
    jira = JIRA(server=SERVER, token_auth=token)

    name = args.filter_name
    jql = f'filter in ("{name}")'

    try:
        issues = jira.search_issues(jql_str=jql, maxResults=args.max_results, fields="components")
    except Exception as exc:
        print(f"ERROR running JQL: {jql}")
        print(str(exc))
        sys.exit(1)

    comp_counts = Counter()
    for issue in issues:
        for comp in (issue.fields.components or []):
            comp_counts[comp.name] += 1

    print(f"FILTER_NAME: {name}")
    print(f"EXECUTED_JQL: {jql}")
    print(f"ISSUES_FETCHED: {len(issues)}")
    print(f"UNIQUE_COMPONENTS: {len(comp_counts)}")
    for comp_name in sorted(comp_counts):
        print(f"{comp_name}|{comp_counts[comp_name]}")


if __name__ == "__main__":
    main()

