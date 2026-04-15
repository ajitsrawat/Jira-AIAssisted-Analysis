#!/usr/bin/env python3
"""
Download and analyse attachments from Jira issues.
Supports: .xlsx/.xls (openpyxl/xlrd), .zip (extract + inspect), .txt/.log/.csv (plain text).
Usage:
    python analyse_jira_attachments.py [ISSUE_KEY ...]
    e.g.  python analyse_jira_attachments.py CFXFM-10736 CFXFM-10589
"""
import os
import sys
import io
import zipfile
import json
import tarfile

try:
    from jira import JIRA
except ImportError:
    print("pip install jira", file=sys.stderr); sys.exit(1)

try:
    import openpyxl
except ImportError:
    openpyxl = None

JIRA_SERVER = "https://jiradc2.ext.net.nokia.com/"
OUT_DIR     = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "generated", "attachments"
)


# ── credentials ──────────────────────────────────────────────────────────────
def get_credentials():
    user  = os.environ.get("JIRA_USER")
    token = os.environ.get("JIRA_TOKEN")
    if user and token:
        return user.strip(), token.strip()
    creds_file = os.environ.get("JIRA_CREDENTIALS_FILE", "JiraAccess.txt")
    with open(creds_file) as f:
        lines = [l.strip() for l in f if l.strip()]
    return lines[0], lines[1]


# ── download raw bytes for an attachment ─────────────────────────────────────
def download_attachment(jira_client, attachment):
    url = attachment.content          # direct download URL
    resp = jira_client._session.get(url)
    resp.raise_for_status()
    return resp.content


# ── analyse Excel ─────────────────────────────────────────────────────────────
def analyse_excel(data: bytes, filename: str) -> dict:
    if openpyxl is None:
        return {"error": "openpyxl not installed — pip install openpyxl"}
    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    result = {"sheets": {}}
    for sh_name in wb.sheetnames:
        ws = wb[sh_name]
        rows = []
        for row in ws.iter_rows(values_only=True):
            # skip fully-empty rows
            if any(c is not None and str(c).strip() != "" for c in row):
                rows.append([str(c) if c is not None else "" for c in row])
        result["sheets"][sh_name] = rows
    wb.close()
    return result


# ── analyse ZIP ───────────────────────────────────────────────────────────────
def analyse_zip(data: bytes, filename: str) -> dict:
    result = {"files": []}
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            for info in zf.infolist():
                entry = {
                    "name": info.filename,
                    "size_compressed": info.compress_size,
                    "size_original":   info.file_size,
                    "preview": None,
                }
                # preview small text-like files
                ext = os.path.splitext(info.filename)[1].lower()
                if ext in (".txt", ".log", ".csv", ".xml", ".json", ".cfg", ".conf", ".yaml", ".yml") \
                        and info.file_size < 200_000:
                    try:
                        with zf.open(info) as fh:
                            raw = fh.read(4096)
                            entry["preview"] = raw.decode("utf-8", errors="replace")
                    except Exception:
                        pass
                result["files"].append(entry)
    except zipfile.BadZipFile as e:
        result["error"] = str(e)
    return result


def analyse_tar(data: bytes, filename: str) -> dict:
    result = {"files": []}
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as tf:
            for member in tf.getmembers():
                if not member.isfile():
                    continue
                entry = {
                    "name": member.name,
                    "size_original": member.size,
                    "preview": None,
                }
                ext = os.path.splitext(member.name)[1].lower()
                if ext in (".txt", ".log", ".csv", ".xml", ".json", ".cfg", ".conf", ".yaml", ".yml") \
                        and member.size < 200_000:
                    try:
                        fh = tf.extractfile(member)
                        if fh is not None:
                            raw = fh.read(4096)
                            entry["preview"] = raw.decode("utf-8", errors="replace")
                    except Exception:
                        pass
                result["files"].append(entry)
    except tarfile.TarError as e:
        result["error"] = str(e)
    return result


# ── analyse plain text ────────────────────────────────────────────────────────
def analyse_text(data: bytes, filename: str) -> dict:
    text = data.decode("utf-8", errors="replace")
    lines = text.splitlines()
    return {
        "total_lines": len(lines),
        "preview": "\n".join(lines[:60]),
    }


# ── dispatch ──────────────────────────────────────────────────────────────────
def analyse(data: bytes, filename: str) -> dict:
    lower = filename.lower()
    ext = os.path.splitext(filename)[1].lower()
    if ext in (".xlsx", ".xlsm", ".xls"):
        return analyse_excel(data, filename)
    elif ext == ".zip":
        return analyse_zip(data, filename)
    elif lower.endswith(".tar.gz") or lower.endswith(".tgz") or ext == ".tar":
        return analyse_tar(data, filename)
    elif ext in (".txt", ".log", ".csv", ".xml", ".json", ".cfg", ".conf"):
        return analyse_text(data, filename)
    else:
        return {"note": f"No analyser for {ext}, raw bytes saved only"}


# ── pretty-print analysis result ──────────────────────────────────────────────
def print_analysis(issue_key: str, filename: str, analysis: dict):
    print(f"\n{'='*70}")
    print(f"  ATTACHMENT: {filename}  [{issue_key}]")
    print(f"{'='*70}")

    if "error" in analysis:
        print(f"  ERROR: {analysis['error']}")
        return

    if "note" in analysis:
        print(f"  NOTE: {analysis['note']}")
        return

    # Excel
    if "sheets" in analysis:
        for sh, rows in analysis["sheets"].items():
            print(f"\n  Sheet: '{sh}'  ({len(rows)} data rows)")
            if not rows:
                print("    (empty)")
                continue
            # Detect header row (first row)
            header = rows[0]
            print(f"  Columns ({len(header)}): {' | '.join(str(h)[:20] for h in header)}")
            print(f"  First 30 data rows:")
            for r in rows[1:31]:
                print("    " + " | ".join(str(c)[:25] for c in r))
            if len(rows) > 31:
                print(f"    ... ({len(rows)-1} total data rows)")

    # ZIP
    if "files" in analysis:
        print(f"  ZIP contents ({len(analysis['files'])} files):")
        for f in analysis["files"]:
            print(f"    {f['name']}  ({f['size_original']:,} bytes)")
            if f.get("preview"):
                print("    --- preview ---")
                for line in f["preview"].splitlines()[:20]:
                    print(f"      {line}")
                print("    ---------------")

    # Text
    if "total_lines" in analysis:
        print(f"  Lines: {analysis['total_lines']}")
        print("  Preview:")
        for line in analysis["preview"].splitlines():
            print(f"    {line}")


# ── main ──────────────────────────────────────────────────────────────────────
def main():
    issue_keys = sys.argv[1:] if len(sys.argv) > 1 else ["CFXFM-10736", "CFXFM-10589"]

    user, token = get_credentials()
    print(f"Connecting to {JIRA_SERVER} as {user} ...")
    jira = JIRA(server=JIRA_SERVER, token_auth=token)

    os.makedirs(OUT_DIR, exist_ok=True)
    summary_all = {}

    for key in issue_keys:
        print(f"\nFetching issue {key} ...")
        try:
            issue = jira.issue(key)
        except Exception as e:
            print(f"  Error: {e}"); continue

        atts = getattr(issue.fields, "attachment", []) or []
        print(f"  Found {len(atts)} attachment(s)")

        if not atts:
            print("  (no attachments)")
            continue

        issue_dir = os.path.join(OUT_DIR, key)
        os.makedirs(issue_dir, exist_ok=True)
        summary_all[key] = []

        for att in atts:
            fname   = att.filename
            size    = att.size
            mime    = att.mimeType
            author  = getattr(att.author, "displayName", "?")
            created = str(att.created)[:19]

            print(f"  Downloading: {fname}  ({size:,} bytes, {mime})  by {author} on {created}")
            try:
                raw = download_attachment(jira, att)
            except Exception as e:
                print(f"    Download error: {e}"); continue

            # save raw file
            save_path = os.path.join(issue_dir, fname)
            with open(save_path, "wb") as fp:
                fp.write(raw)
            print(f"    Saved to {save_path}")

            # analyse
            analysis = analyse(raw, fname)
            print_analysis(key, fname, analysis)

            # save analysis JSON
            analysis_path = os.path.join(issue_dir, fname + ".analysis.json")
            with open(analysis_path, "w", encoding="utf-8") as fp:
                json.dump(analysis, fp, indent=2, ensure_ascii=False, default=str)
            print(f"\n  Analysis saved: {analysis_path}")

            summary_all[key].append({
                "filename": fname,
                "size": size,
                "mime": mime,
                "author": author,
                "created": created,
                "analysis_file": analysis_path,
            })

    # save overall summary
    summary_path = os.path.join(OUT_DIR, "summary.json")
    with open(summary_path, "w", encoding="utf-8") as fp:
        json.dump(summary_all, fp, indent=2, ensure_ascii=False)
    print(f"\n[Summary saved to {summary_path}]")


if __name__ == "__main__":
    main()
