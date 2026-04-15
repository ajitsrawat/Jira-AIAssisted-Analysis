"""
Generate TTS audio from kafkaProducer_KPP_narrations.txt using edge-tts.
Produces one MP3 per slide (slide_01.mp3 ... slide_22.mp3) and one combined MP3.
Requires: pip install edge-tts
"""
import asyncio
import os
import sys

def read_narrations(path):
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    # Split by double newline, skip empty and comment lines
    blocks = []
    for block in content.split("\n\n"):
        block = block.strip()
        if not block or block.startswith("#"):
            continue
        blocks.append(block)
    return blocks

async def generate_audio():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    narrations_path = os.path.join(script_dir, "kafkaProducer_KPP_narrations.txt")
    out_dir = os.path.join(script_dir, "kafkaProducer_KPP_audio")
    os.makedirs(out_dir, exist_ok=True)

    try:
        import edge_tts
    except ImportError:
        print("Installing edge-tts...")
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "edge-tts", "-q"])
        import edge_tts

    blocks = read_narrations(narrations_path)
    print(f"Found {len(blocks)} narration blocks.")

    # Voice: en-US-GuyNeural (male, clear) or en-US-JennyNeural (female)
    voice = "en-US-GuyNeural"
    communicate = edge_tts.Communicate

    for i, text in enumerate(blocks, start=1):
        out_file = os.path.join(out_dir, f"slide_{i:02d}.mp3")
        print(f"Generating {out_file} ...")
        await communicate(text, voice).save(out_file)

    # Concatenate with ffmpeg if available
    list_path = os.path.join(out_dir, "concat_list.txt")
    combined_path = os.path.join(out_dir, "kafkaProducer_KPP_narration_full.mp3")
    with open(list_path, "w", encoding="utf-8") as f:
        for i in range(1, len(blocks) + 1):
            f.write(f"file 'slide_{i:02d}.mp3'\n")

    try:
        import subprocess
        cmd = [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", list_path, "-c", "copy", combined_path
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        print(f"Combined audio: {combined_path}")
    except (FileNotFoundError, subprocess.CalledProcessError):
        print("ffmpeg not found or failed. Use the per-slide MP3s in", out_dir)

    print("Done. Audio files in:", out_dir)

if __name__ == "__main__":
    asyncio.run(generate_audio())
