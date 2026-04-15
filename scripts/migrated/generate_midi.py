"""
Generate MIDI file from Mandukya / Raga Bhairav melody.
Raga Bhairav: S r G M P d N S' — Sa = C4 (MIDI 60).
"""
import struct

# Scale degree to MIDI note (Sa = C4 = 60; komal re=61, G=63, M=65, P=67, komal dha=68, N=70, S'=72)
SCALE_TO_MIDI = [60, 61, 63, 65, 67, 68, 70, 72]

BASE_DUR = 0.42  # seconds per unit (match HTML demo)
TICKS_PER_QUARTER = 480
BPM = 72
SEC_PER_BEAT = 60.0 / BPM
TICKS_PER_SEC = TICKS_PER_QUARTER / SEC_PER_BEAT

def vlq(n):
    """Encode variable-length quantity for MIDI delta time."""
    if n < 128:
        return bytes([n])
    out = []
    while n:
        out.append(n & 0x7F)
        n >>= 7
    out.reverse()
    for i in range(len(out) - 1):
        out[i] |= 0x80
    return bytes(out)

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
    out = bytearray()

    # Header chunk
    out.extend(b"MThd")
    out.extend(struct.pack(">I", 6))
    out.extend(struct.pack(">HHH", 0, 1, TICKS_PER_QUARTER))

    # Track chunk - events
    track = bytearray()

    # Tempo: microseconds per quarter note
    us_per_quarter = int(60_000_000 / BPM)
    track.extend(vlq(0))
    track.extend(bytes([0xFF, 0x51, 0x03]))
    track.extend(struct.pack(">I", us_per_quarter)[1:4])

    for phrase in melody:
        for deg, dur_unit in zip(phrase["notes"], phrase["durs"]):
            note = SCALE_TO_MIDI[deg]
            dur_sec = dur_unit * BASE_DUR
            delta_ticks = int(dur_sec * TICKS_PER_SEC)
            # Note On (channel 0, velocity 80) — play immediately after previous
            track.extend(vlq(0))
            track.extend(bytes([0x90, note, 80]))
            # Note Off after delta_ticks (note duration)
            track.extend(vlq(delta_ticks))
            track.extend(bytes([0x80, note, 0]))
        # Short pause between phrases
        gap = int(0.25 * TICKS_PER_SEC)
        track.extend(vlq(gap))

    # End of track
    track.extend(vlq(0))
    track.extend(bytes([0xFF, 0x2F, 0x00]))

    out.extend(b"MTrk")
    out.extend(struct.pack(">I", len(track)))
    out.extend(track)

    out_path = "mandukya-raga-bhairav.mid"
    with open(out_path, "wb") as f:
        f.write(out)
    print(f"Written: {out_path}")

if __name__ == "__main__":
    main()
