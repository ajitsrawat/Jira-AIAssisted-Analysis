#!/usr/bin/env python3
"""
Print paths and suggested commands for the Code Analysis practical workflow.

Usage:
  python code_analysis_workflow.py CFXFM-12345 [CFXFM-12346 ...]
  python code_analysis_workflow.py --keys-file path/to/keys.txt

keys.txt: one issue key per line (# comments and blank lines ignored).
"""

from __future__ import annotations

import argparse
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
ANALYSIS_SUBDIR = os.path.join(".cursor", "generated", "AI analysis and Results")


def analysis_dir() -> str:
    return os.path.join(REPO_ROOT, ANALYSIS_SUBDIR)


def paths_for_key(key: str) -> tuple[str, str, str, str]:
    base = analysis_dir()
    bundle = os.path.join(base, f"{key}_analysis_bundle.json")
    ai_result = os.path.join(base, f"{key}_ai_result.json")
    bulk_script = os.path.join(SCRIPT_DIR, "bulk_refresh_ai_results_from_bundles.py")
    return bundle, ai_result, base, bulk_script


def load_keys_from_file(path: str) -> list[str]:
    keys = []
    with open(path, "r", encoding="utf-8") as fp:
        for line in fp:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            keys.append(line.split()[0])
    return keys


def main() -> int:
    parser = argparse.ArgumentParser(description="Code Analysis workflow path/command helper.")
    parser.add_argument("keys", nargs="*", help="Issue keys, e.g. CFXFM-12345")
    parser.add_argument("--keys-file", help="File with one key per line")
    args = parser.parse_args()

    keys: list[str] = list(args.keys)
    if args.keys_file:
        if not os.path.isfile(args.keys_file):
            print(f"Not found: {args.keys_file}", file=sys.stderr)
            return 1
        keys.extend(load_keys_from_file(args.keys_file))
    keys = [k.strip() for k in keys if k.strip()]
    if not keys:
        parser.print_help()
        print("\nExample: python code_analysis_workflow.py CFXFM-10748", file=sys.stderr)
        return 1

    bundle0, ai0, base, bulk_script = paths_for_key(keys[0])

    print("=== Code Analysis workflow (paths) ===\n")
    print(f"Analysis output folder:\n  {base}\n")
    for k in keys:
        b, a, _, _ = paths_for_key(k)
        print(f"{k}")
        print(f"  bundle:      {b}")
        print(f"  ai_result:   {a}")
        print()

    print("=== Suggested commands (run from repo root) ===\n")
    py = sys.executable
    keys_csv = " ".join(keys)
    print(f"# Refresh rule-based *_ai_result.json for these keys (draft from bundle):")
    print(f'{py} "{bulk_script}" {keys_csv}')
    print()
    print("# Refresh ALL bundles in the analysis folder (no args = every *_analysis_bundle.json found):")
    print(f'{py} "{bulk_script}"')
    print()
    print("GUI reminders:")
    print("  - Phase A: Generate / Force Regenerate Bundle on one issue; inspect bundle + Code Analysis.")
    print("  - Phase B: Generate Bundles (All in list), then bulk_refresh or Cursor, then Load AI Results (All).")
    print()
    print("Full checklist:")
    print(f"  {os.path.join(REPO_ROOT, '.cursor', 'templates', 'code_analysis_practical_workflow.md')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
