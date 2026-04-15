"""
Create a single MP4 video from:
  - kafkaProducer_KPP_Slides.html (22 slides)
  - kafkaProducer_KPP_narration_full.mp3 (or per-slide MP3s for timing)

Steps:
  1. Capture each slide as PNG using Playwright.
  2. Get duration of each slide's audio (from slide_XX.mp3).
  3. Build video with ffmpeg: each image shown for its audio duration, then mux with full audio.

Requires: pip install playwright && playwright install chromium
          ffmpeg on PATH
"""
import asyncio
import os
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
HTML_PATH = os.path.join(SCRIPT_DIR, "kafkaProducer_KPP_Slides.html")
AUDIO_DIR = os.path.join(SCRIPT_DIR, "kafkaProducer_KPP_audio")
FULL_AUDIO = os.path.join(AUDIO_DIR, "kafkaProducer_KPP_narration_full.mp3")
OUT_DIR = os.path.join(SCRIPT_DIR, "kafkaProducer_KPP_video")
SLIDES_COUNT = 22


def get_audio_duration_sec(mp3_path):
    """Return duration in seconds using ffprobe."""
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", mp3_path
    ]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=10)
        return float(out.stdout.strip())
    except Exception as e:
        print(f"Warning: could not get duration for {mp3_path}: {e}")
        return 5.0  # fallback


async def capture_slides():
    """Capture each Reveal.js slide as PNG using Playwright."""
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        print("Installing playwright...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "playwright", "-q"])
        subprocess.check_call([sys.executable, "-m", "playwright", "install", "chromium"])
        from playwright.async_api import async_playwright

    os.makedirs(OUT_DIR, exist_ok=True)
    # Use file:// for local HTML
    html_uri = "file:///" + HTML_PATH.replace("\\", "/")

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1280, "height": 720})
        await page.goto(html_uri, wait_until="networkidle", timeout=30000)
        # Wait for Reveal and Mermaid to be ready
        await page.wait_for_selector(".reveal .slides section", timeout=10000)
        await asyncio.sleep(2)  # allow Mermaid to render

        for i in range(SLIDES_COUNT):
            # Reveal.js hash: #/0, #/1, ...
            await page.goto(f"{html_uri}#/{i}", wait_until="domcontentloaded", timeout=10000)
            await asyncio.sleep(0.5)
            slide_el = page.locator(".reveal .slides section").nth(i)
            await slide_el.screenshot(path=os.path.join(OUT_DIR, f"slide_{i+1:02d}.png"))
            print(f"Captured slide {i+1}/{SLIDES_COUNT}")

        await browser.close()


def build_video():
    """Build MP4 from images + full audio using per-slide durations."""
    durations = []
    for i in range(1, SLIDES_COUNT + 1):
        mp3 = os.path.join(AUDIO_DIR, f"slide_{i:02d}.mp3")
        if os.path.isfile(mp3):
            d = get_audio_duration_sec(mp3)
            durations.append(d)
        else:
            durations.append(5.0)

    # Concat demuxer for images with duration (ffmpeg)
    # Paths in concat.txt are relative to current dir; run ffmpeg from OUT_DIR
    concat_path = os.path.join(OUT_DIR, "concat.txt")
    with open(concat_path, "w", encoding="utf-8") as f:
        for i in range(SLIDES_COUNT):
            name = f"slide_{i+1:02d}.png"
            f.write(f"file '{name}'\n")
            if i < SLIDES_COUNT - 1:
                f.write(f"duration {durations[i]:.3f}\n")
        f.write(f"file 'slide_{SLIDES_COUNT:02d}.png'\n")

    out_mp4 = os.path.join(OUT_DIR, "kafkaProducer_KPP_training.mp4")
    audio_abs = os.path.abspath(FULL_AUDIO)
    cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", "concat.txt",
        "-i", audio_abs,
        "-c:v", "libx264", "-preset", "medium", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k",
        "-shortest",
        "-pix_fmt", "yuv420p",
        "kafkaProducer_KPP_training.mp4"
    ]
    print("Building video with ffmpeg...")
    subprocess.run(cmd, check=True, cwd=OUT_DIR)
    print("Output:", out_mp4)
    print("Output:", out_mp4)


async def main():
    if not os.path.isfile(HTML_PATH):
        print("Missing:", HTML_PATH)
        return
    if not os.path.isfile(FULL_AUDIO):
        print("Missing:", FULL_AUDIO, "- run generate_tts_audio.py first and create combined MP3")
        return

    await capture_slides()
    build_video()


if __name__ == "__main__":
    asyncio.run(main())
