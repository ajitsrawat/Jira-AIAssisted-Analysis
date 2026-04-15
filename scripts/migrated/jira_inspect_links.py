#!/usr/bin/env python3
"""Inspect how User Stories FEE1-1502 and LCC-1195 are linked to Epic CFX1-1013."""
import os
import json
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jira_query_script import get_credentials
from jira import JIRA

def main():
    user, token = get_credentials()
    jira = JIRA(server=os.environ.get("JIRA_SERVER", "https://jiradc2.ext.net.nokia.com/"), token_auth=token)

    epic_key = "CFX1-1013"
    story_keys = ["FEE1-1502", "LCC-1195"]

    print("=== Epic", epic_key, "===")
    try:
        epic = jira.issue(epic_key)
        print("  Summary:", (epic.fields.summary or "")[:70])
        print("  Issue links (outward/inward):")
        for link in (epic.fields.issuelinks or []):
            link_type = getattr(link, "type", None)
            type_name = getattr(link_type, "name", None) if link_type else None
            inward = getattr(link, "inwardIssue", None)
            outward = getattr(link, "outwardIssue", None)
            inward_key = getattr(inward, "key", None) if inward else None
            outward_key = getattr(outward, "key", None) if outward else None
            print(f"    type={type_name!r} inward={inward_key!r} outward={outward_key!r}")
        # Also try raw/names for custom fields
        if hasattr(epic.fields, "parent"):
            print("  parent:", getattr(epic.fields.parent, "key", epic.fields.parent))
    except Exception as e:
        print("  Error:", e)

    for skey in story_keys:
        print("\n=== User Story", skey, "===")
        try:
            story = jira.issue(skey)
            print("  Project:", getattr(story.fields.project, "key", None))
            print("  Type:", getattr(story.fields.issuetype, "name", None))
            print("  Summary:", (story.fields.summary or "")[:70])
            print("  parent:", getattr(story.fields.parent, "key", None) if getattr(story.fields, "parent", None) else None)
            print("  Issue links:")
            for link in (story.fields.issuelinks or []):
                link_type = getattr(link, "type", None)
                type_name = getattr(link_type, "name", None) if link_type else None
                inward = getattr(link, "inwardIssue", None)
                outward = getattr(link, "outwardIssue", None)
                inward_key = getattr(inward, "key", None) if inward else None
                outward_key = getattr(outward, "key", None) if outward else None
                print(f"    type={type_name!r} inward={inward_key!r} outward={outward_key!r}")
        except Exception as e:
            print("  Error:", e)

if __name__ == "__main__":
    main()

    # Also test JQL for User Stories linked to CFX1-1013 via Parent
    print("\n=== JQL test: User Stories linked to CFX1-1013 (Parent) ===")
    try:
        user, token = get_credentials()
        jira = JIRA(server=os.environ.get("JIRA_SERVER", "https://jiradc2.ext.net.nokia.com/"), token_auth=token)
        q = '(project = FEE1 OR project = LCC) AND type = "User Story" AND issue in linkedIssues("CFX1-1013", "is parent of")'
        print("JQL:", q)
        r = jira.search_issues(q, maxResults=20)
        print("Count:", len(r))
        for i in r:
            print(" ", i.key, i.fields.project.key, (i.fields.summary or "")[:50])
    except Exception as e:
        print("Error:", e)
