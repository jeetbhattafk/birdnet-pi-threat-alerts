"""Noise-aware reliability filtering for BirdNET-Pi detections."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

_MEAN_VOLUME_PATTERN = re.compile(r"mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB")


def get_mean_volume_db(audio_path: str | Path, ffmpeg_bin: str = "ffmpeg", timeout: int = 20) -> float | None:
    """Return the FFmpeg volumedetect mean volume for an audio clip.

    FFmpeg prints volumedetect output to stderr, so both stdout and stderr are
    searched. ``None`` is returned if the file is missing, FFmpeg fails, or the
    value cannot be parsed.
    """
    path = Path(audio_path).expanduser()
    if not path.exists() or not path.is_file():
        return None

    command = [
        ffmpeg_bin,
        "-hide_banner",
        "-nostats",
        "-i",
        str(path),
        "-af",
        "volumedetect",
        "-f",
        "null",
        "/dev/null",
    ]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None

    combined_output = f"{result.stdout}\n{result.stderr}"
    match = _MEAN_VOLUME_PATTERN.search(combined_output)
    if not match:
        return None

    return float(match.group(1))


def classify_noise_reliability(confidence: float, noise_db: float | None) -> str:
    """Classify whether a detection should be trusted under noisy conditions.

    The threshold is deliberately lightweight for Raspberry Pi 3. It is not a
    full weather classifier; it is a context filter that uses background audio
    level as a proxy for rain/wind interference.
    """
    if noise_db is None:
        return "UNKNOWN_AUDIO"
    if noise_db > -25 and confidence < 0.85:
        return "SUPPRESS_NOISY_DETECTION"
    if noise_db > -25:
        return "ALLOW_BUT_MARK_NOISY"
    return "ALLOW_CLEAR"
