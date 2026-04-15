#!/usr/bin/env python3
"""Assign Jira issue to an allowlisted R&R user."""
import argparse
import os
import sys

from jira import JIRA

from rr_jira_users import all_users, resolve_user

JIRA_SERVER = "https://jiradc2.ext.net.nokia.com/"


def get_credentials():
    user = os.environ.get("JIRA_USER")
    token = os.environ.get("JIRA_TOKEN")
    if user and token:
        return user.strip(), token.strip()

    creds_file = os.environ.get("JIRA_CREDENTIALS_FILE", "JiraAccess.txt")
    if not os.path.isfile(creds_file):
        raise RuntimeError(f"Missing credentials file: {creds_file}")
    with open(creds_file, encoding="utf-8") as fh:
        lines = [x.strip() for x in fh if x.strip()]
    if len(lines) < 2:
        raise RuntimeError(f"Invalid credentials file: {creds_file}")
    return lines[0], lines[1]


def parse_args():
    parser = argparse.ArgumentParser(description="Assign Jira issue to allowlisted R&R user.")
    parser.add_argument("--issue-key", help="Issue key, e.g. CFXFM-10261")
    parser.add_argument("--user", help="User identifier (email, username, user_key, or display name)")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Actually update Jira assignment. Without this flag, only dry-run output is shown.",
    )
    parser.add_argument(
        "--list-users",
        action="store_true",
        help="List allowlisted users and exit.",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    if args.list_users:
        for user in all_users():
            print(f"{user['display_name']} | {user['email']} | {user['username']} | {user['user_key']}")
        return

    if not args.issue_key or not args.user:
        print("ERROR: --issue-key and --user are required unless --list-users is used.", file=sys.stderr)
        sys.exit(2)

    issue_key = args.issue_key.strip().upper()
    user = resolve_user(args.user)
    if not user:
        print(f"ERROR: user '{args.user}' is not in allowlisted dataset.", file=sys.stderr)
        print("Use --list-users to view allowed users.", file=sys.stderr)
        sys.exit(2)

    _, token = get_credentials()
    jira = JIRA(server=JIRA_SERVER, token_auth=token)
    issue = jira.issue(issue_key)

    current_assignee = getattr(issue.fields.assignee, "displayName", None) if issue.fields.assignee else None
    print(f"Issue: {issue.key} | Current assignee: {current_assignee or '(unassigned)'}")
    print(
        "Target user: "
        f"{user['display_name']} | {user['email']} | username={user['username']} | key={user['user_key']}"
    )

    if not args.apply:
        print("Dry-run only. Use --apply to perform assignment.")
        return

    # Jira DC username assignment path.
    jira.assign_issue(issue, user["username"])
    refreshed = jira.issue(issue_key)
    new_assignee = getattr(refreshed.fields.assignee, "displayName", None) if refreshed.fields.assignee else None
    print(f"Assignment updated. New assignee: {new_assignee or '(unassigned)'}")


if __name__ == "__main__":
    main()

