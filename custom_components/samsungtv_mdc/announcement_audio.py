"""Generate one bounded WAV containing gong and speech, with no public TTS files."""

from __future__ import annotations

import asyncio
import io
import wave
from pathlib import Path

from homeassistant.exceptions import HomeAssistantError

RATE = 24000
GONG_DIR = Path(__file__).parent / "assets" / "gongs"


class AnnouncementError(HomeAssistantError):
    """An operator-safe announcement error with no source message contents."""


GONG_IDS = ("doppelgong", "dreiklang", "wachgong", "hinweis", "aufruf")


def load_gongs() -> dict[str, bytes]:
    result = {"none": b""}
    for slug in GONG_IDS:
        with wave.open(str(GONG_DIR / f"{slug}.wav"), "rb") as source:
            if (source.getnchannels(), source.getsampwidth(), source.getframerate()) != (
                1,
                2,
                RATE,
            ):
                raise ValueError("Invalid packaged gong format")
            result[slug] = source.readframes(source.getnframes())
    return result


def make_wav(gong: bytes, speech: bytes) -> tuple[bytes, float]:
    gap = bytes(round(0.3 * RATE) * 2) if gong and speech else b""
    pcm = gong + gap + speech
    duration = len(pcm) / (RATE * 2)
    if not pcm or len(pcm) % 2 or duration > 100:
        raise AnnouncementError("Die Ansage ist leer oder länger als 100 Sekunden.")
    out = io.BytesIO()
    with wave.open(out, "wb") as target:
        target.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        target.writeframes(pcm)
    return out.getvalue(), duration


async def decode_speech(binary: str, data: bytes) -> bytes:
    if not data or len(data) > 10 * 1024 * 1024:
        raise AnnouncementError("Die Sprachdatei ist leer oder zu groß.")
    process = await asyncio.create_subprocess_exec(
        binary,
        "-v",
        "error",
        "-nostdin",
        "-protocol_whitelist",
        "pipe",
        "-i",
        "pipe:0",
        "-t",
        "91",
        "-threads",
        "1",
        "-f",
        "s16le",
        "-ac",
        "1",
        "-ar",
        str(RATE),
        "pipe:1",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        async with asyncio.timeout(30):
            pcm, _stderr = await process.communicate(data)
    except BaseException:
        if process.returncode is None:
            process.kill()
        await process.wait()
        raise
    if process.returncode or not pcm:
        raise AnnouncementError("Die TTS-Sprachdatei konnte nicht verarbeitet werden.")
    if len(pcm) > RATE * 2 * 90:
        raise AnnouncementError(
            "Die Sprachausgabe ist länger als 90 Sekunden. Bitte den Text kürzen."
        )
    return pcm
