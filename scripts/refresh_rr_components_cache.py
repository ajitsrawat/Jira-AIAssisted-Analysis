#!/usr/bin/env python3
"""Refresh cached R&R_Components dataset and validation helper module."""
import json
import os
from datetime import date
from pathlib import Path

from jira import JIRA

SERVER = "https://jiradc2.ext.net.nokia.com/"
FILTER_NAME = "R&R_Components"


def get_credentials():
    user = os.environ.get("JIRA_USER")
    token = os.environ.get("JIRA_TOKEN")
    if user and token:
        return user.strip(), token.strip()

    p = Path(os.environ.get("JIRA_CREDENTIALS_FILE", "JiraAccess.txt"))
    lines = [x.strip() for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    return lines[0], lines[1]


def write_python_module(out_path: Path, payload: dict):
    fetched_on = payload["fetched_on"]
    filter_name = payload["filter_name"]
    components = payload["components"]
    total_issues = payload["issue_sample_size"]

    lines = []
    lines.append('"""')
    lines.append("Cached component names from Jira filter R&R_Components.")
    lines.append("")
    lines.append(f"Fetched: {fetched_on}  ({len(components)} components, {total_issues} issues scanned)")
    lines.append("")
    lines.append("Rule:")
    lines.append('  If a suggested component is NOT in RR_COMPONENTS, call it out.')
    lines.append("")
    lines.append("Refresh:")
    lines.append("  python refresh_rr_components_cache.py")
    lines.append('"""')
    lines.append("")
    lines.append(f'FILTER_NAME = "{filter_name}"')
    lines.append(f'FETCHED_ON = "{fetched_on}"')
    lines.append(f"ISSUE_SAMPLE_SIZE = {total_issues}")
    lines.append("")
    lines.append("RR_COMPONENTS = [")
    for item in components:
        # keep ASCII output; unicode escapes if needed
        comp_name = item["name"].encode("unicode_escape").decode("ascii")
        lines.append(f'    "{comp_name}",')
    lines.append("]")
    lines.append("")
    lines.append("RR_COMPONENT_COUNTS = {")
    for item in components:
        comp_name = item["name"].encode("unicode_escape").decode("ascii")
        lines.append(f'    "{comp_name}": {int(item["issue_count"])},')
    lines.append("}")
    lines.append("")
    lines.append("_RR_SET = {name.lower(): name for name in RR_COMPONENTS}")
    lines.append("")
    lines.append("def is_in_rr_components(name: str) -> bool:")
    lines.append('    return name.lower() in _RR_SET')
    lines.append("")
    lines.append("def normalize_rr_component(name: str) -> str | None:")
    lines.append('    return _RR_SET.get(name.lower())')
    lines.append("")
    lines.append("def validate_suggested_components(suggested: list[str]) -> dict:")
    lines.append('    valid = []')
    lines.append('    invalid = []')
    lines.append('    for name in suggested:')
    lines.append("        if is_in_rr_components(name):")
    lines.append("            valid.append(normalize_rr_component(name) or name)")
    lines.append("        else:")
    lines.append("            invalid.append(name)")
    lines.append("    return {")
    lines.append('        "valid": valid,')
    lines.append('        "invalid": invalid,')
    lines.append('        "all_valid": len(invalid) == 0,')
    lines.append("    }")
    lines.append("")
    lines.append('if __name__ == "__main__":')
    lines.append('    import sys')
    lines.append('    args = sys.argv[1:]')
    lines.append('    if not args:')
    lines.append('        print(f"RR_COMPONENTS cache: {len(RR_COMPONENTS)} components (fetched {FETCHED_ON})")')
    lines.append('    else:')
    lines.append('        result = validate_suggested_components(args)')
    lines.append('        print(result)')
    lines.append("")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    _, token = get_credentials()
    jira = JIRA(server=SERVER, token_auth=token)

    jql = f'filter in ("{FILTER_NAME}")'
    issues = jira.search_issues(jql_str=jql, maxResults=5000, fields="components")

    counts = {}
    for issue in issues:
        for comp in (issue.fields.components or []):
            counts[comp.name] = counts.get(comp.name, 0) + 1

    components = [{"name": k, "issue_count": counts[k]} for k in sorted(counts)]
    payload = {
        "filter_name": FILTER_NAME,
        "filter_jql": jql,
        "fetched_on": str(date.today()),
        "issue_sample_size": len(issues),
        "components": components,
    }

    generated_json = Path(".cursor/generated/rr_components_dataset.json")
    generated_json.parent.mkdir(parents=True, exist_ok=True)
    generated_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    module_path = Path(".cursor/scripts/rr_components.py")
    write_python_module(module_path, payload)

    print(f"Wrote {generated_json}")
    print(f"Wrote {module_path}")
    print(f"Components: {len(components)} | Issues scanned: {len(issues)}")


if __name__ == "__main__":
    main()

