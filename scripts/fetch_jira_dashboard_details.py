#!/usr/bin/env python3
"""Fetch Jira dashboard metadata and gadgets/panels details."""
import argparse
import json
import os
import re
import sys
from pathlib import Path

from jira import JIRA

SERVER = "https://jiradc2.ext.net.nokia.com"


def get_credentials():
    user = os.environ.get("JIRA_USER")
    token = os.environ.get("JIRA_TOKEN")
    if user and token:
        return user.strip(), token.strip()

    creds_file = os.environ.get("JIRA_CREDENTIALS_FILE", "JiraAccess.txt")
    p = Path(creds_file)
    if not p.exists():
        raise RuntimeError(f"Missing Jira credentials file: {creds_file}")
    lines = [x.strip() for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    if len(lines) < 2:
        raise RuntimeError(f"Credentials file {creds_file} must have at least 2 lines")
    return lines[0], lines[1]


def try_json(session, url):
    try:
        resp = session.get(url)
        return {"ok": True, "status": resp.status_code, "data": resp.json()}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def parse_gadgets_from_html(html):
    # Fallback extraction for Jira DC deployments where gadget REST may differ.
    out = []
    # Common dashboard item signatures in HTML/JS payload.
    patterns = [
        r'data-module-key="([^"]+)"',
        r'"moduleKey"\s*:\s*"([^"]+)"',
        r'"gadgetTitle"\s*:\s*"([^"]+)"',
    ]
    for pat in patterns:
        vals = re.findall(pat, html)
        for v in vals:
            out.append(v.strip())
    # De-duplicate preserving order.
    seen = set()
    uniq = []
    for item in out:
        if item and item not in seen:
            seen.add(item)
            uniq.append(item)
    return uniq


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", required=True, type=int, help="Dashboard ID")
    args = parser.parse_args()

    _, token = get_credentials()
    jira = JIRA(server=SERVER + "/", token_auth=token)

    did = args.id
    meta_url = f"{SERVER}/rest/api/2/dashboard/{did}"
    gadgets_urls = [
        f"{SERVER}/rest/api/2/dashboard/{did}/gadget",
        f"{SERVER}/rest/api/2/dashboard/{did}/gadgets",
        f"{SERVER}/rest/api/2/dashboard/{did}/items",
        f"{SERVER}/rest/api/latest/dashboard/{did}/items",
        f"{SERVER}/rest/dashboards/1.0/{did}",
        f"{SERVER}/rest/dashboards/1.0/{did}/gadgets",
    ]
    page_url = f"{SERVER}/secure/Dashboard.jspa?selectPageId={did}"

    result = {"dashboard_id": did, "meta": None, "gadget_endpoints": {}, "html_fallback": {}}
    result["meta"] = try_json(jira._session, meta_url)
    for url in gadgets_urls:
        result["gadget_endpoints"][url] = try_json(jira._session, url)

    html_resp = jira._session.get(page_url)
    html = html_resp.text
    result["html_fallback"] = {
        "status": html_resp.status_code,
        "url": page_url,
        "html_len": len(html),
        "extracted_signatures": parse_gadgets_from_html(html),
    }

    out_dir = Path(".cursor/generated")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"dashboard_{did}_details.json"
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(str(out_path))

    # Human summary
    if result["meta"]["ok"]:
        data = result["meta"]["data"]
        print(f"Dashboard: {data.get('name')} (id={data.get('id')})")
    else:
        print("Dashboard metadata fetch failed")

    found = []
    for url, payload in result["gadget_endpoints"].items():
        if payload["ok"]:
            data = payload["data"]
            if isinstance(data, dict):
                for key in ("gadgets", "items", "values"):
                    if key in data and isinstance(data[key], list):
                        found.extend(data[key])
            elif isinstance(data, list):
                found.extend(data)

    if found:
        print(f"Gadget/panel entries found via REST: {len(found)}")
    else:
        print("No gadget list returned by REST endpoints; used HTML fallback signatures.")
        print(f"Fallback signatures found: {len(result['html_fallback']['extracted_signatures'])}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

