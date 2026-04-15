"""
Automate the full pipeline: Report (Markdown or Word) → Training script + Slides (HTML) → Narrations → TTS → Video.

Usage:
  python automate_av_from_report.py <path_to_report.md|.doc|.docx> [--output-dir DIR] [--skip-video]

Steps:
  0. If input is .doc / .docx, convert to Markdown with pandoc (--extract-media into output folder).
  1. Parse report into slides (## and ### sections; skips intro/meta).
  2. Generate training script (markdown), narrations.txt, and slides HTML.
  3. Generate TTS audio (edge-tts) → per-slide MP3s + combined MP3.
  4. Capture slides (Playwright) and build MP4 with ffmpeg.

Requires: pandoc (for Word inputs), edge-tts, playwright (+ chromium), ffmpeg.
"""
import argparse
import asyncio
import html
import os
import quopri
import re
import subprocess
import sys

# Markdown images: ![alt](url_or_path) — url may be https://, relative path, or ./file.png
_MD_IMG = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")

_WORD_EXTS = frozenset({".doc", ".docx"})


def _extract_confluence_mhtml_html(doc_path):
    """
    Confluence 'Word' export is often MHTML: multipart/related with a quoted-printable text/html part.
    Returns decoded HTML, or None if this does not look like that format.
    """
    with open(doc_path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    if len(text) < 200:
        return None
    if "multipart" not in text[:2500].lower() or "content-type: text/html" not in text[:2500].lower():
        return None
    low = text.lower()
    idx = low.find("content-type: text/html")
    if idx < 0:
        return None
    sub = text[idx:]
    if "\n\n" in sub[:800]:
        h_end = sub.find("\n\n")
        step = 2
    elif "\r\n\r\n" in sub[:800]:
        h_end = sub.find("\r\n\r\n")
        step = 4
    else:
        return None
    body = sub[h_end + step :]
    boundary_at = body.find("\n------=")
    if boundary_at >= 0:
        body = body[:boundary_at]
    body = body.strip()
    if not body.startswith("<"):
        return None
    try:
        dec = quopri.decodestring(body.encode("latin-1", errors="replace"))
        return dec.decode("utf-8", errors="replace")
    except Exception:
        return body


def _run_pandoc(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        print("pandoc not found on PATH. Install pandoc or convert the document to .md manually.")
        sys.exit(1)


def convert_word_to_markdown(doc_path, base_dir, stem):
    """
    Write <stem>.md under base_dir and extract media into base_dir (e.g. media/).
    .docx: pandoc directly. .doc: try Confluence MHTML + pandoc -f html, else pandoc -f doc.
    """
    md_out = os.path.join(base_dir, stem + ".md")
    os.makedirs(base_dir, exist_ok=True)
    media_base = os.path.abspath(base_dir)
    ext = os.path.splitext(doc_path)[1].lower()

    if ext == ".docx":
        cmd = [
            "pandoc",
            os.path.abspath(doc_path),
            "-o",
            md_out,
            f"--extract-media={media_base}",
            "--wrap=none",
        ]
        r = _run_pandoc(cmd)
        if r.returncode != 0:
            print("pandoc failed:", r.stderr or r.stdout or "(no output)")
            sys.exit(1)
        print(f"Converted Word document to: {md_out}")
        return md_out

    # .doc — Confluence export is usually MHTML, not legacy Word binary
    if ext == ".doc":
        html_blob = _extract_confluence_mhtml_html(doc_path)
        if html_blob:
            html_path = os.path.join(base_dir, "_confluence_source.html")
            with open(html_path, "w", encoding="utf-8") as f:
                f.write(html_blob)
            print("Detected Confluence MHTML in .doc; converting HTML via pandoc...")
            cmd = [
                "pandoc",
                html_path,
                "-f",
                "html",
                "-o",
                md_out,
                f"--extract-media={media_base}",
                "--wrap=none",
            ]
            r = _run_pandoc(cmd)
            if r.returncode != 0:
                print("pandoc (html) failed:", r.stderr or r.stdout or "(no output)")
                sys.exit(1)
            print(f"Converted to: {md_out}")
            return md_out
        # Fallback: true binary .doc
        cmd = [
            "pandoc",
            "-f",
            "doc",
            os.path.abspath(doc_path),
            "-o",
            md_out,
            f"--extract-media={media_base}",
            "--wrap=none",
        ]
        r = _run_pandoc(cmd)
        if r.returncode != 0:
            print("pandoc cannot read this .doc file.", r.stderr or r.stdout or "")
            print("Tip: open in Word and save as .docx, or export from Confluence as PDF/HTML.")
            sys.exit(1)
        print(f"Converted Word document to: {md_out}")
        return md_out

    print("Unsupported extension:", ext)
    sys.exit(1)

def parse_report(path):
    """Parse markdown report into list of {title, content_md, narration}."""
    with open(path, "r", encoding="utf-8") as f:
        raw = f.read()

    slides = []
    # Split by #, ##, or ### (at line start) — pandoc/Word often uses single #
    parts = re.split(r"\n(?=#{1,3}\s)", raw)
    for part in parts:
        part = part.strip()
        if not part:
            continue
        lines = part.split("\n")
        if not lines:
            continue
        first = lines[0]
        if first.startswith("### "):
            title = first[4:].strip()
        elif first.startswith("## "):
            title = first[3:].strip()
        elif first.startswith("# "):
            title = first[2:].strip()
        else:
            continue
        if re.match(r"^(Questions asked|session notes|Diagram Reference|Timing Summary)", title, re.I):
            continue
        if "PlantUML" in title or title.startswith("UML"):
            continue
        body = "\n".join(lines[1:]).strip()
        if not body:
            continue
        if len(body) < 20 and not re.search(r"!\[[^\]]*\]\([^)]+\)", body):
            continue
        narration = md_to_narration(body)
        has_mermaid = "```mermaid" in body or "``` mermaid" in body.lower()
        has_image = bool(_MD_IMG.search(body))
        if len(narration) < 30 and not has_mermaid and not has_image:
            continue
        if len(narration) < 30 and has_mermaid:
            narration = title + "."  # placeholder for diagram-only slide
        if len(narration) < 30 and has_image and not has_mermaid:
            narration = title + "."  # diagram slide; alt text may be empty
        slides.append({
            "title": title,
            "content_md": body,
            "narration": narration[:3000],
        })
    return slides


def md_to_narration(md):
    """Convert markdown section to plain-text narration."""
    out = []
    in_code = False
    for line in md.split("\n"):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        line = re.sub(r"^\s*[-*]\s+", "", line)
        line = re.sub(r"!\[([^\]]*)\]\([^)]+\)", lambda m: (m.group(1).strip() + " ") if m.group(1).strip() else "", line)
        line = re.sub(r"\*\*([^*]+)\*\*", r"\1", line)
        line = re.sub(r"`([^`]+)`", r"\1", line)
        line = line.strip()
        if line and not line.startswith("#") and not line.startswith("|"):
            out.append(line)
    text = " ".join(out)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def write_narrations(slides, out_path):
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        for s in slides:
            f.write(s["narration"])
            f.write("\n\n")
    print(f"Wrote {out_path} ({len(slides)} blocks)")


def _escape_html_mermaid(text):
    """Escape only </script> so template does not close the script tag. No < or > escaping so Mermaid gets raw syntax."""
    return text.replace("</script>", "<\\/script>").replace("</SCRIPT>", "<\\/SCRIPT>")


def _mermaid_html_block(mermaid_text):
    """Emit script template + empty mermaid div; JS will copy raw text into div so Mermaid parses correctly."""
    escaped = _escape_html_mermaid(mermaid_text.strip())
    return f'<script type="text/template" class="mermaid-template">{escaped}</script><div class="mermaid"></div>'


def _md_fragment_to_html(fragment):
    """Bold/code in a text fragment (no markdown images). Matches non-image line processing."""
    f = fragment
    f = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", f)
    f = re.sub(r"`([^`]+)`", r"<code>\1</code>", f)
    return f


def mixed_md_to_html(s):
    """Text + optional ![alt](src) segments → HTML. src supports http(s):// and paths relative to slides.html."""
    if not s:
        return ""
    parts = []
    pos = 0
    for m in _MD_IMG.finditer(s):
        if m.start() > pos:
            parts.append(_md_fragment_to_html(s[pos:m.start()]))
        alt, src = m.group(1), m.group(2).strip()
        src_esc = html.escape(src, quote=True)
        alt_esc = html.escape(alt, quote=True)
        parts.append(
            f'<img src="{src_esc}" alt="{alt_esc}" class="slide-img" loading="lazy" />'
        )
        pos = m.end()
    if pos < len(s):
        parts.append(_md_fragment_to_html(s[pos:]))
    return "".join(parts)


def md_to_html_content(md):
    out = []
    in_ul = False
    lines = md.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        # Code fence: ```mermaid ... ``` or ``` ... ``` (generic, skip)
        if stripped.startswith("```"):
            if in_ul:
                out.append("</ul>")
                in_ul = False
            # Check for mermaid block
            lang = stripped[3:].strip().lower()
            if lang.startswith("mermaid"):
                i += 1
                mermaid_lines = []
                while i < len(lines) and not lines[i].strip().startswith("```"):
                    mermaid_lines.append(lines[i])
                    i += 1
                if mermaid_lines:
                    mermaid_text = "\n".join(mermaid_lines).strip()
                    out.append(_mermaid_html_block(mermaid_text))
                if i < len(lines):
                    i += 1  # skip closing ```
                continue
            # Other code block: skip until closing ```
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                i += 1
            if i < len(lines):
                i += 1
            continue
        line = stripped
        if not line:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            i += 1
            continue
        if line.startswith("- ") or line.startswith("* "):
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            content = line[2:].strip()
            if _MD_IMG.search(content):
                out.append(f"<li>{mixed_md_to_html(content)}</li>")
            else:
                content = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", content)
                content = re.sub(r"`([^`]+)`", r"<code>\1</code>", content)
                out.append(f"<li>{content}</li>")
        else:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if _MD_IMG.search(line):
                out.append(f"<p>{mixed_md_to_html(line)}</p>")
            else:
                line = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", line)
                line = re.sub(r"`([^`]+)`", r"<code>\1</code>", line)
                out.append(f"<p>{line}</p>")
        i += 1
    if in_ul:
        out.append("</ul>")
    return "\n".join(out)


def write_slides_html(slides, report_title, out_path):
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    sections = []
    for s in slides:
        content_html = md_to_html_content(s["content_md"])
        title_esc = html.escape(s["title"])
        sections.append(f"""
      <section>
        <h2>{title_esc}</h2>
        {content_html}
      </section>""")
    html_document = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{report_title} — Training Slides</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/reveal.js@4.6.1/dist/reveal.css" />
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/reveal.js@4.6.1/dist/theme/white.css" />
  <style>
    .reveal {{ font-size: 28px; }}
    .reveal h2 {{ font-size: 1.4em; margin-bottom: 0.6em; }}
    .reveal ul {{ margin: 0.4em 0; }}
    .reveal li {{ margin: 0.2em 0; }}
    .reveal .mermaid {{ margin: 0.4em 0; }}
    .reveal img.slide-img {{ max-width: 100%; max-height: 52vh; width: auto; height: auto; display: block; margin: 0.4em auto; object-fit: contain; }}
  </style>
</head>
<body>
  <div class="reveal">
    <div class="slides">
{"".join(sections)}
    </div>
  </div>
  <script src="https://cdn.jsdelivr.net/npm/reveal.js@4.6.1/dist/reveal.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
  <script>
    Reveal.initialize({{ hash: true, slideNumber: true }});
    mermaid.initialize({{ startOnLoad: false, theme: 'neutral', securityLevel: 'loose' }});
    Reveal.on('ready', function() {{
      document.querySelectorAll('.mermaid-template').forEach(function(script) {{
        var div = script.nextElementSibling;
        if (div && div.classList.contains('mermaid')) {{
          div.textContent = script.textContent;
        }}
      }});
      document.querySelectorAll('.mermaid-template').forEach(function(s) {{ s.remove(); }});
      mermaid.run();
    }});
  </script>
</body>
</html>"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html_document)
    print(f"Wrote {out_path} ({len(slides)} slides)")


def write_training_script(slides, report_title, out_path):
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    lines = [f"# {report_title} — Training Script", "", "Source: report", ""]
    for i, s in enumerate(slides, 1):
        lines.append(f"## [SLIDE {i}] {s['title']}")
        lines.append("")
        lines.append("**Narration:**")
        n = s["narration"]
        lines.append(f"\"{n[:500]}{'...' if len(n) > 500 else ''}\"")
        lines.append("")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"Wrote {out_path}")


async def run_tts(narrations_path, audio_dir, voice="en-US-GuyNeural"):
    try:
        import edge_tts
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "edge-tts", "-q"])
        import edge_tts
    with open(narrations_path, "r", encoding="utf-8") as f:
        blocks = [b.strip() for b in f.read().split("\n\n") if b.strip() and not b.strip().startswith("#")]
    os.makedirs(audio_dir, exist_ok=True)
    for i, text in enumerate(blocks, 1):
        out_file = os.path.join(audio_dir, f"slide_{i:02d}.mp3")
        print(f"TTS {i}/{len(blocks)} ...")
        await edge_tts.Communicate(text, voice).save(out_file)
    list_path = os.path.join(audio_dir, "concat_list.txt")
    full_mp3 = os.path.join(audio_dir, "narration_full.mp3")
    with open(list_path, "w", encoding="utf-8") as f:
        for i in range(1, len(blocks) + 1):
            f.write(f"file 'slide_{i:02d}.mp3'\n")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", list_path, "-c", "copy", full_mp3],
            check=True, capture_output=True, cwd=audio_dir,
        )
        print(f"Combined: {full_mp3}")
    except (FileNotFoundError, subprocess.CalledProcessError):
        pass
    return len(blocks), full_mp3


def get_duration(mp3_path):
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", mp3_path],
            capture_output=True, text=True, check=True, timeout=10,
        )
        return float(out.stdout.strip())
    except Exception:
        return 5.0


async def capture_and_video(html_path, audio_dir, full_mp3, num_slides, video_dir):
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "playwright", "-q"])
        subprocess.check_call([sys.executable, "-m", "playwright", "install", "chromium"])
        from playwright.async_api import async_playwright

    os.makedirs(video_dir, exist_ok=True)
    html_uri = "file:///" + os.path.abspath(html_path).replace("\\", "/")

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1280, "height": 720})
        await page.goto(html_uri, wait_until="networkidle", timeout=30000)
        await page.wait_for_selector(".reveal .slides section", timeout=10000)
        await asyncio.sleep(2.5)
        # Wait for Mermaid to finish rendering (all .mermaid divs get svg, or none exist)
        try:
            await page.wait_for_function(
                "() => { const m = document.querySelectorAll('.mermaid'); return m.length === 0 || m.length === document.querySelectorAll('.mermaid svg').length; }",
                timeout=15000,
            )
        except Exception:
            pass
        await asyncio.sleep(0.5)
        total = num_slides
        for i in range(total):
            try:
                await page.goto(f"{html_uri}#/{i}", wait_until="domcontentloaded", timeout=15000)
            except Exception:
                pass
            await asyncio.sleep(1.2)
            el = page.locator(".reveal .slides section").nth(i)
            await el.screenshot(path=os.path.join(video_dir, f"slide_{i+1:02d}.png"))
            print(f"Captured slide {i+1}/{total}")
        await browser.close()

    durations = []
    for i in range(1, num_slides + 1):
        mp3 = os.path.join(audio_dir, f"slide_{i:02d}.mp3")
        durations.append(get_duration(mp3) if os.path.isfile(mp3) else 5.0)

    concat_path = os.path.join(video_dir, "concat.txt")
    with open(concat_path, "w", encoding="utf-8") as f:
        for i in range(num_slides):
            f.write(f"file 'slide_{i+1:02d}.png'\n")
            f.write(f"duration {durations[i]:.3f}\n")
        f.write(f"file 'slide_{num_slides:02d}.png'\n")

    out_mp4 = os.path.join(video_dir, "training.mp4")
    audio_abs = os.path.abspath(full_mp3)
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "concat.txt",
        "-i", audio_abs,
        "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
        "-c:v", "libx264", "-preset", "medium", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k", "-shortest", "-pix_fmt", "yuv420p",
        "training.mp4",
    ], check=True, cwd=video_dir)
    print(f"Output video: {out_mp4}")


async def main():
    parser = argparse.ArgumentParser(description="Report → A/V training (script, slides, TTS, video)")
    parser.add_argument("report", help="Path to report: .md, .doc, or .docx (.doc/.docx converted with pandoc)")
    parser.add_argument("--output-dir", "-o", help="Base output directory (default: <report_stem>_av)")
    parser.add_argument("--skip-video", action="store_true", help="Only generate script, slides, and audio")
    parser.add_argument("--voice", default="en-US-GuyNeural", help="TTS voice")
    args = parser.parse_args()

    report_path = os.path.abspath(args.report)
    if not os.path.isfile(report_path):
        print("Report not found:", report_path)
        sys.exit(1)

    doc_stem = os.path.splitext(os.path.basename(report_path))[0]
    base = args.output_dir or (doc_stem + "_av")
    base_dir = os.path.join(os.path.dirname(report_path), base)
    os.makedirs(base_dir, exist_ok=True)

    report_title = doc_stem.replace("_", " ").replace("-", " ").title()

    ext = os.path.splitext(report_path)[1].lower()
    if ext in _WORD_EXTS:
        print("Converting Word document with pandoc (this may take a moment)...")
        report_path = convert_word_to_markdown(report_path, base_dir, doc_stem)

    print("Parsing report...")
    slides = parse_report(report_path)
    if not slides:
        print("No slides extracted. Ensure report has ## or ### sections.")
        sys.exit(1)
    print(f"Extracted {len(slides)} slides.")

    narrations_path = os.path.join(base_dir, "narrations.txt")
    script_path = os.path.join(base_dir, "training_script.md")
    html_path = os.path.join(base_dir, "slides.html")
    audio_dir = os.path.join(base_dir, "audio")
    video_dir = os.path.join(base_dir, "video")

    write_narrations(slides, narrations_path)
    write_training_script(slides, report_title, script_path)
    write_slides_html(slides, report_title, html_path)

    print("Generating TTS audio...")
    num_slides, full_mp3 = await run_tts(narrations_path, audio_dir, args.voice)

    if args.skip_video:
        print("Skipping video (--skip-video). Done.")
        return

    print("Capturing slides and building video...")
    await capture_and_video(html_path, audio_dir, full_mp3, num_slides, video_dir)

    print("Done. Outputs in:", base_dir)


if __name__ == "__main__":
    asyncio.run(main())
