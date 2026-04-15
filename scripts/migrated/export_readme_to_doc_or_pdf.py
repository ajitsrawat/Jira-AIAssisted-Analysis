"""
Generate README_AV_From_Report.pdf and README_AV_From_Report.docx from README_AV_From_Report.md.
Run from project root: python export_readme_to_doc_or_pdf.py
"""
import os
import re
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
MD_PATH = os.path.join(SCRIPT_DIR, "README_AV_From_Report.md")
HTML_PATH = os.path.join(SCRIPT_DIR, "README_AV_From_Report.html")
PDF_PATH = os.path.join(SCRIPT_DIR, "README_AV_From_Report.pdf")
DOCX_PATH = os.path.join(SCRIPT_DIR, "README_AV_From_Report.docx")


def get_md_content():
    with open(MD_PATH, "r", encoding="utf-8") as f:
        return f.read()


def try_pandoc_pdf():
    """Try generating PDF via pandoc (requires pandoc + LaTeX or pandoc's pdf engine)."""
    try:
        subprocess.run(
            ["pandoc", MD_PATH, "-o", PDF_PATH, "--pdf-engine=xelatex", "-V", "geometry:margin=1in"],
            check=True, capture_output=True, timeout=60, cwd=SCRIPT_DIR,
        )
        return True
    except (FileNotFoundError, subprocess.CalledProcessError):
        return False


def try_pandoc_docx():
    """Try generating DOCX via pandoc."""
    try:
        subprocess.run(
            ["pandoc", MD_PATH, "-o", DOCX_PATH],
            check=True, capture_output=True, timeout=30, cwd=SCRIPT_DIR,
        )
        return True
    except (FileNotFoundError, subprocess.CalledProcessError):
        return False


def build_docx_with_python_docx():
    """Build DOCX using python-docx from the markdown content."""
    try:
        from docx import Document
        from docx.shared import Pt
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "python-docx", "-q"])
        from docx import Document
        from docx.shared import Pt

    doc = Document()
    content = get_md_content()
    lines = content.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        if stripped.startswith("# "):
            doc.add_heading(stripped[2:].strip(), level=0)
        elif stripped.startswith("## "):
            doc.add_heading(stripped[3:].strip(), level=1)
        elif stripped.startswith("### "):
            doc.add_heading(stripped[4:].strip(), level=2)
        elif stripped.startswith("```"):
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if code_lines:
                p = doc.add_paragraph()
                run = p.add_run("\n".join(code_lines))
                run.font.name = "Consolas"
                run.font.size = Pt(9)
            if i < len(lines) and lines[i].strip().startswith("```"):
                i += 1
            continue
        elif stripped.startswith("|") and "|" in stripped[1:]:
            cells = [c.strip() for c in stripped.split("|")[1:-1]]
            i += 1
            if i < len(lines) and re.match(r"^\|[\s\-:]+\|", lines[i]):
                i += 1
            rows = [cells]
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().split("|")[1:-1]])
                i += 1
            if rows:
                t = doc.add_table(rows=len(rows), cols=len(rows[0]))
                for ri, row in enumerate(rows):
                    for ci, cell in enumerate(row):
                        if ci < len(t.rows[ri].cells):
                            t.rows[ri].cells[ci].text = cell
            continue
        elif stripped.startswith("- ") or stripped.startswith("* "):
            doc.add_paragraph(stripped[2:].strip(), style="List Bullet")
        elif re.match(r"^\d+\.\s", stripped):
            doc.add_paragraph(re.sub(r"^\d+\.\s+", "", stripped), style="List Number")
        else:
            doc.add_paragraph(stripped)
        i += 1

    doc.save(DOCX_PATH)
    return True


def main():
    if not os.path.isfile(MD_PATH):
        print("README_AV_From_Report.md not found. Run from project root.")
        sys.exit(1)

    print("Generating DOCX...")
    if try_pandoc_docx():
        print("  ->", DOCX_PATH, "(via pandoc)")
    elif build_docx_with_python_docx():
        print("  ->", DOCX_PATH, "(via python-docx)")
    else:
        print("  Failed. Install pandoc or python-docx.")

    print("Generating PDF...")
    if try_pandoc_pdf():
        print("  ->", PDF_PATH, "(via pandoc)")
    else:
        print("  Pandoc/PDF failed. To get PDF:")
        print("  1. Open README_AV_From_Report.html in Chrome or Edge")
        print("  2. Press Ctrl+P -> Save as PDF")
        print("  Or install pandoc and a PDF engine (e.g. MiKTeX) and run again.")


if __name__ == "__main__":
    main()
