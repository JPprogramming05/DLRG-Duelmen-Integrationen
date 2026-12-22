"""Reproduce the five original DLRG announcement chimes (CC0)."""

import json
import math
import struct
import wave
from pathlib import Path

RATE = 24000
SOUNDS = [
    ("doppelgong", "Doppelgong", [(0, 523.25), (0.48, 392.0)], 1.65),
    ("dreiklang", "Dreiklang", [(0, 523.25), (0.32, 659.25), (0.64, 783.99)], 1.85),
    ("wachgong", "Tiefer Wachgong", [(0, 261.63), (0.48, 392.0), (0.96, 523.25)], 2.25),
    ("hinweis", "Kurzer Hinweis", [(0, 659.25), (0.22, 880.0)], 1.1),
    ("aufruf", "Sanfter Aufruf", [(0, 392.0), (0.4, 587.33), (0.8, 783.99)], 2.2),
]
ROOT = Path(__file__).parents[1] / "custom_components/samsungtv_mdc/assets/gongs"
ROOT.mkdir(parents=True, exist_ok=True)
metadata = []
for slug, name, notes, duration in SOUNDS:
    samples = []
    for i in range(round(duration * RATE)):
        t = i / RATE
        value = 0.0
        for start, frequency in notes:
            age = t - start
            if age < 0:
                continue
            envelope = min(1.0, age / 0.012) * math.exp(-age * 4.3)
            value += envelope * (
                math.sin(2 * math.pi * frequency * age)
                + 0.22 * math.sin(2 * math.pi * frequency * 2 * age)
                + 0.08 * math.sin(2 * math.pi * frequency * 3 * age)
            )
        value *= min(1.0, (duration - t) / 0.04)
        samples.append(value)
    scale = 0.65 * 32767 / max(abs(v) for v in samples)
    with wave.open(str(ROOT / f"{slug}.wav"), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        out.writeframes(b"".join(struct.pack("<h", round(v * scale)) for v in samples))
    metadata.append({"id": slug, "name": name, "duration": duration, "file": f"{slug}.wav"})
(ROOT / "index.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n")
(ROOT / "LICENSE.txt").write_text(
    "Original DLRG announcement chimes, generated mathematically for this project.\nDedicated to the public domain under CC0 1.0: https://creativecommons.org/publicdomain/zero/1.0/\n"
)
