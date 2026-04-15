"""
Render Mandukya Raga Bhairav melody to WAV so it plays in Windows Media Player etc.
Uses only Python stdlib (wave + array). Same melody as the MIDI / HTML demo.
"""
import wave
import array
import math

# Raga Bhairav: Sa = C4 = 261.63 Hz; scale degrees 0-7
Sa = 261.63
SCALE = [
    Sa,
    Sa * 2 ** (1 / 12),
    Sa * 2 ** (4 / 12),
    Sa * 2 ** (5 / 12),
    Sa * 2 ** (7 / 12),
    Sa * 2 ** (8 / 12),
    Sa * 2 ** (11 / 12),
    Sa * 2 ** (12 / 12),
]

SAMPLE_RATE = 44100
BASE_DUR = 0.42

melody = [
    {"notes": [0, 3, 2, 3, 4, 3, 2, 3], "durs": [2, 1, 1, 1, 1, 1, 1, 2]},
    {"notes": [3, 4, 5, 4, 3, 2, 1, 0], "durs": [1, 1, 1, 1, 1, 1, 1, 2]},
    {"notes": [0, 0, 3, 2, 3, 4, 5, 4], "durs": [1, 1, 1, 1, 1, 1, 1, 2]},
    {"notes": [3, 4, 3, 2, 1, 0, 0, 0], "durs": [1, 1, 1, 1, 1, 2, 2, 1]},
    {"notes": [4, 3, 2, 3, 4, 4, 3], "durs": [1, 1, 1, 1, 1, 1, 2]},
    {"notes": [3, 2, 1, 0, 6, 0, 1, 2], "durs": [1, 1, 1, 1, 1, 1, 1, 2]},
    {"notes": [3, 4, 5, 4, 3, 2, 3], "durs": [1, 1, 1, 1, 1, 1, 2]},
    {"notes": [4, 3, 2, 1, 0, 0, 0], "durs": [1, 1, 1, 1, 2, 2, 1]},
    {"notes": [3, 2, 3, 4, 3, 2, 1, 0], "durs": [1, 1, 1, 1, 1, 1, 1, 2]},
    {"notes": [1, 2, 3, 4, 5, 4, 3, 2], "durs": [1, 1, 1, 1, 1, 1, 1, 2]},
    {"notes": [4, 3, 4, 5, 6, 5, 4, 3], "durs": [1, 1, 1, 1, 1, 1, 1, 2]},
    {"notes": [2, 3, 2, 1, 0, 0, 0], "durs": [1, 1, 1, 1, 2, 2, 1]},
    {"notes": [4, 3, 4, 5, 4, 3, 2, 3], "durs": [1, 1, 1, 1, 1, 1, 1, 2]},
    {"notes": [5, 4, 3, 2, 1, 0, 6, 0], "durs": [1, 1, 1, 1, 1, 1, 1, 2]},
    {"notes": [3, 4, 5, 6, 5, 4, 3, 2], "durs": [1, 1, 1, 1, 1, 1, 1, 2]},
    {"notes": [3, 2, 1, 0, 0, 0, 0], "durs": [1, 1, 1, 2, 2, 2, 1]},
    {"notes": [0, 3, 2, 3, 4, 3, 2, 3], "durs": [2, 1, 1, 1, 1, 1, 1, 2]},
    {"notes": [3, 4, 5, 4, 3, 2, 1, 0], "durs": [1, 1, 1, 1, 1, 1, 1, 2]},
    {"notes": [0, 0, 3, 2, 3, 4, 5, 4], "durs": [1, 1, 1, 1, 1, 1, 1, 2]},
    {"notes": [3, 4, 3, 2, 1, 0, 0, 0], "durs": [1, 1, 1, 1, 1, 2, 2, 2]},
]

def main():
    samples = array.array("h")
    for phrase in melody:
        for deg, dur_unit in zip(phrase["notes"], phrase["durs"]):
            freq = SCALE[deg]
            dur_sec = dur_unit * BASE_DUR
            n_frames = int(SAMPLE_RATE * dur_sec)
            for i in range(n_frames):
                t = i / SAMPLE_RATE
                env = 1.0
                if n_frames > 0:
                    if i < SAMPLE_RATE * 0.02:
                        env = i / (SAMPLE_RATE * 0.02)
                    elif i > n_frames - SAMPLE_RATE * 0.02:
                        env = (n_frames - i) / (SAMPLE_RATE * 0.02)
                val = int(8000 * env * math.sin(2 * math.pi * freq * t))
                samples.append(max(-32767, min(32767, val)))
        for _ in range(int(SAMPLE_RATE * 0.25)):
            samples.append(0)

    out_path = "mandukya-raga-bhairav.wav"
    with wave.open(out_path, "w") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(samples.tobytes())
    print(f"Written: {out_path}")
    print("You can play this in Windows Media Player.")


if __name__ == "__main__":
    main()
