"""Extract audio from a media file into one consistent format.

Output is always mono, 32-bit float WAV. Float avoids adding quantisation noise
on top of signals that may already be close to the noise floor.
"""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from . import SonicTraceError

DEFAULT_RATE = 2000  # Hz. Propeller tones and low harmonics sit below ~500 Hz.


def _tool(name):
    path = shutil.which(name)
    if path is None:
        raise SonicTraceError(
            f"'{name}' was not found. Install FFmpeg (https://ffmpeg.org) and "
            "make sure it is on your PATH."
        )
    return path


def _run(cmd, doing):
    result = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if result.returncode != 0:
        tail = "\n".join(result.stderr.strip().splitlines()[-3:])
        raise SonicTraceError(f"{doing} failed: {tail or 'no details from FFmpeg'}")
    return result.stdout


def ffmpeg_version():
    """First line of ``ffmpeg -version``; resampling depends on the build."""
    return _run([_tool("ffmpeg"), "-version"], "Checking FFmpeg").splitlines()[0]


def probe(path):
    """Return facts about the first audio stream of ``path``."""
    path = Path(path)
    if not path.is_file():
        raise SonicTraceError(f"Input file not found: {path}")
    out = _run(
        [_tool("ffprobe"), "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=codec_name,sample_rate,channels,start_time",
         "-of", "json", str(path)],
        f"Reading {path.name}",
    )
    streams = json.loads(out).get("streams", [])
    if not streams:
        raise SonicTraceError(f"{path.name} has no audio stream.")
    s = streams[0]
    return {
        "codec": s.get("codec_name"),
        "sample_rate_hz": int(s["sample_rate"]),
        "channels": int(s["channels"]),
        "start_time_s": s.get("start_time"),
    }


def extract_audio(path, wav_path, rate=DEFAULT_RATE, channel=None):
    """Write the audio of ``path`` to ``wav_path`` as mono float WAV.

    Channels are averaged unless ``channel`` (0-based) picks one. Averaging can
    cancel a tone that arrives out of phase on two microphones, so it is worth
    trying single channels on a stereo recording.

    ``async=1`` pads missing audio with silence and ``first_pts=0`` pads a late
    start, so that t=0 in the WAV is t=0 in the video. Neither stretches audio.
    Returns the source facts from :func:`probe`.
    """
    if rate <= 0:
        raise SonicTraceError("Sample rate must be positive.")
    info = probe(path)
    if rate > info["sample_rate_hz"]:
        raise SonicTraceError(
            f"Requested {rate} Hz but the source is {info['sample_rate_hz']} Hz; "
            "upsampling adds no information."
        )
    filters = []
    if channel is not None:
        if not 0 <= channel < info["channels"]:
            raise SonicTraceError(
                f"Channel {channel} does not exist; the source has "
                f"{info['channels']} (numbered from 0)."
            )
        filters.append(f"pan=mono|c0=c{channel}")
    filters.append(f"aresample={rate}:async=1:first_pts=0")

    wav_path = Path(wav_path)
    if wav_path.exists() and wav_path.samefile(path):
        raise SonicTraceError("The output WAV would overwrite the input file.")
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    _run(
        [_tool("ffmpeg"), "-v", "error", "-nostdin", "-y", "-i", str(path),
         "-map", "0:a:0", "-vn", "-af", ",".join(filters),
         "-ac", "1", "-c:a", "pcm_f32le", str(wav_path)],
        f"Extracting audio from {Path(path).name}",
    )
    return info


def load_wav(path):
    """Return ``(samples, rate)`` for a mono WAV written by this module."""
    rate, x = wavfile.read(path)
    if x.ndim != 1:
        raise SonicTraceError("Expected a mono WAV.")
    if x.size == 0:
        raise SonicTraceError("The extracted audio is empty.")
    if not np.all(np.isfinite(x)):
        raise SonicTraceError("The extracted audio contains invalid samples.")
    return x.astype(np.float32), rate
