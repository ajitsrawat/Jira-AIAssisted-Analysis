#!/usr/bin/env python3
"""Scan .tar/.tar.gz attachment for Kafka alarm sequence evidence."""
import argparse
import json
import os
import re
import tarfile
from pathlib import Path


PATTERNS = [
    re.compile(r"236-1183"),
    re.compile(r"236-1184"),
    re.compile(r"236-1185"),
    re.compile(r"236-1186"),
    re.compile(r"ExternalKafkaBrokerActive"),
    re.compile(r"ExternalKafkaBrokerBackup"),
]


def is_relevant(member_name: str) -> bool:
    low = member_name.lower()
    return (
        low.endswith(".log")
        or low.endswith(".txt")
        or low.endswith(".cfg")
    )


def scan_member(tf: tarfile.TarFile, member: tarfile.TarInfo):
    fh = tf.extractfile(member)
    if fh is None:
        return {"name": member.name, "matches": 0, "lines": []}

    raw = fh.read()
    text = raw.decode("utf-8", errors="replace")
    lines_out = []
    for line in text.splitlines():
        if any(p.search(line) for p in PATTERNS):
            lines_out.append(line)
    return {"name": member.name, "matches": len(lines_out), "lines": lines_out[:200]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tar", required=True, help="Path to tar/tar.gz file")
    parser.add_argument("--out", default=".cursor/generated/CFXFM-10261_kafka_alarm_scan.json")
    args = parser.parse_args()

    tar_path = Path(args.tar)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    results = {"tar": str(tar_path), "files_scanned": 0, "files_with_matches": 0, "entries": []}
    with tarfile.open(tar_path, "r:*") as tf:
        for member in tf.getmembers():
            if not member.isfile() or not is_relevant(member.name):
                continue
            results["files_scanned"] += 1
            scanned = scan_member(tf, member)
            if scanned["matches"] > 0:
                results["files_with_matches"] += 1
                results["entries"].append(scanned)

    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Scanned files: {results['files_scanned']}")
    print(f"Files with matches: {results['files_with_matches']}")
    print(f"Saved: {out_path}")
    for entry in results["entries"][:5]:
        print(f"- {entry['name']} (matches={entry['matches']})")


if __name__ == "__main__":
    main()

