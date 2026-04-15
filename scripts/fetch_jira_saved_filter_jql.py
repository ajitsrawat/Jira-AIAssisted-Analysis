#!/usr/bin/env python3
"""
Print the JQL stored in Jira for saved filters (by name or numeric id).

Uses the same credentials as refresh_rr_components_cache.py (JIRA_USER+JIRA_TOKEN
or JiraAccess.txt).

On some Jira Server/Data Center builds, GET /rest/api/2/filter/search is not
implemented (HTTP 404). Then use --filter-id, star the filter and use
--from-favourites, or open the filter in the Jira UI (Advanced).

Usage:
  python fetch_jira_saved_filter_jql.py "R&R_Components"
  python fetch_jira_saved_filter_jql.py "R&R_Components" "IMS_26.7"
  python fetch_jira_saved_filter_jql.py --filter-id 663366
  python fetch_jira_saved_filter_jql.py --from-favourites "R&R26.7"
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import requests

SERVER = os.environ.get("JIRA_SERVER", "https://jiradc2.ext.net.nokia.com/").rstrip("/") + "/"


def get_credentials():
    user = os.environ.get("JIRA_USER")
    token = os.environ.get("JIRA_TOKEN")
    if user and token:
        return user.strip(), token.strip()
    p = Path(os.environ.get("JIRA_CREDENTIALS_FILE", "JiraAccess.txt"))
    if not p.is_file():
        root = Path(__file__).resolve().parents[2]
        p = root / "JiraAccess.txt"
    lines = [x.strip() for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    return lines[0], lines[1]


def _bearer_headers(token: str) -> dict:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "X-Atlassian-Token": "no-check",
    }


def _filter_get_by_id(base: str, token: str, fid: int) -> tuple[int, dict | None]:
    r = requests.get(
        f"{base}rest/api/2/filter/{fid}",
        headers=_bearer_headers(token),
        params={"expand": "jql"},
        timeout=60,
    )
    if r.status_code != 200:
        return r.status_code, None
    return r.status_code, r.json()


def _filter_favourites(base: str, token: str) -> list[dict]:
    r = requests.get(
        f"{base}rest/api/2/filter/favourite",
        headers=_bearer_headers(token),
        timeout=60,
    )
    if r.status_code != 200:
        return []
    data = r.json()
    return data if isinstance(data, list) else []


def _print_filter(name_hint: str, f: dict) -> None:
    fid = f.get("id")
    jql = f.get("jql") or ""
    n = (f.get("name") or "").strip()
    print(f"=== Filter name: {n!r}  id={fid}  ({name_hint}) ===")
    print(jql)
    print()


def main() -> int:
    ap = argparse.ArgumentParser(description="Print stored JQL for Jira saved filters.")
    ap.add_argument("names", nargs="*", help="Saved filter names (exact match)")
    ap.add_argument(
        "--filter-id",
        "-i",
        action="append",
        type=int,
        dest="filter_ids",
        default=None,
        help="Numeric filter id (repeatable). Uses GET /rest/api/2/filter/{id}",
    )
    ap.add_argument(
        "--from-favourites",
        action="store_true",
        help="Resolve names against GET /rest/api/2/filter/favourite (exact name match)",
    )
    args = ap.parse_args()

    if not args.filter_ids and not args.names:
        ap.print_help()
        return 1

    _user, token = get_credentials()
    base = SERVER.rstrip("/") + "/"

    for fid in args.filter_ids or []:
        status, data = _filter_get_by_id(base, token, fid)
        if data is None:
            print(f"--filter-id {fid}: HTTP {status}", file=sys.stderr)
            continue
        _print_filter(f"filter id {fid}", data)

    for raw_name in args.names:
        # 1) REST filter search (not available on all instances; use requests to avoid JIRAError on 404)
        url = base + "rest/api/2/filter/search"
        r = requests.get(
            url,
            headers=_bearer_headers(token),
            params={"filterName": raw_name, "expand": "jql"},
            timeout=60,
        )
        if r.status_code == 200:
            data = r.json()
            items = data if isinstance(data, list) else data.get("values") or data.get("filters") or []
            if not items and isinstance(data, dict) and data.get("id"):
                items = [data]
            found = [x for x in items if (x.get("name") or "").strip() == raw_name]
            if not found and len(items) == 1:
                found = items[:1]
            if found:
                _print_filter("filter/search", found[0])
                continue
            print(f"{raw_name}: filter/search returned no exact match.", file=sys.stderr)

        if args.from_favourites:
            fav = _filter_favourites(base, token)
            hit = [x for x in fav if (x.get("name") or "").strip() == raw_name]
            if hit:
                _print_filter("favourite", hit[0])
                continue
            print(f"{raw_name}: not in favourite filters ({len(fav)} loaded).", file=sys.stderr)

        print(
            f"{raw_name}: could not resolve. "
            f"filter/search HTTP {r.status_code} (404 means endpoint not deployed on this Jira). "
            f"Try: star the filter in Jira and re-run with --from-favourites, "
            f"or pass --filter-id <id> from the issue navigator URL (?filter=...).",
            file=sys.stderr,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
