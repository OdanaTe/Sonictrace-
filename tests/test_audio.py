import subprocess

import numpy as np
import pytest
from scipy.io import wavfile

from sonictrace import SonicTraceError
from sonictrace.audio import extract_audio, load_wav


def write(path, x, rate=44100):
    wavfile.write(path, rate, x.astype(np.float32))
    return path


def tone(freq, seconds=4, rate=44100):
    return 0.3 * np.sin(2 * np.pi * freq * np.arange(int(seconds * rate)) / rate)


def rms(x):
    return float(np.sqrt(np.mean(np.square(x))))


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


def test_output_format_and_level(tmp_path):
    info = extract_audio(write(tmp_path / "in.wav", tone(100)), tmp_path / "out.wav")
    x, rate = load_wav(tmp_path / "out.wav")
    assert (rate, info["sample_rate_hz"], info["channels"]) == (2000, 44100, 1)
    assert len(x) == pytest.approx(8000, abs=5)
    assert rms(x[500:-500]) == pytest.approx(0.3 / np.sqrt(2), rel=0.01)


def test_resampling_does_not_alias(tmp_path):
    # Without a low-pass filter, 1700 Hz would appear at 300 Hz.
    extract_audio(write(tmp_path / "in.wav", tone(1700)), tmp_path / "out.wav")
    x, _ = load_wav(tmp_path / "out.wav")
    assert rms(x[500:-500]) < 0.3e-3


def test_channel_choice_avoids_phase_cancellation(tmp_path):
    stereo = np.column_stack([tone(100), -tone(100)])
    src = write(tmp_path / "in.wav", stereo)
    extract_audio(src, tmp_path / "mix.wav")
    extract_audio(src, tmp_path / "left.wav", channel=0)
    assert rms(load_wav(tmp_path / "mix.wav")[0]) < 1e-3
    assert rms(load_wav(tmp_path / "left.wav")[0]) > 0.2
    with pytest.raises(SonicTraceError, match="Channel 2"):
        extract_audio(src, tmp_path / "x.wav", channel=2)


def test_video_with_late_audio_keeps_video_time(tmp_path):
    src = write(tmp_path / "in.wav", tone(100))
    video = tmp_path / "late.mkv"
    ffmpeg("-f", "lavfi", "-i", "testsrc=size=64x64:rate=10:duration=6",
           "-itsoffset", "1.5", "-i", src, "-map", "0:v", "-map", "1:a",
           "-c:v", "mpeg4", "-c:a", "pcm_s16le", video)
    extract_audio(video, tmp_path / "out.wav")
    x, rate = load_wav(tmp_path / "out.wav")
    onset = np.flatnonzero(np.abs(x) > 0.05)[0] / rate
    assert onset == pytest.approx(1.5, abs=0.02)


def test_helpful_errors(tmp_path):
    with pytest.raises(SonicTraceError, match="not found"):
        extract_audio(tmp_path / "missing.mp4", tmp_path / "o.wav")
    junk = tmp_path / "junk.mp4"
    junk.write_bytes(b"this is not a video")
    with pytest.raises(SonicTraceError, match="junk.mp4"):
        extract_audio(junk, tmp_path / "o.wav")
    silent = tmp_path / "silent.mp4"
    ffmpeg("-f", "lavfi", "-i", "testsrc=size=64x64:rate=10:duration=1",
           "-c:v", "mpeg4", silent)
    with pytest.raises(SonicTraceError, match="no audio stream"):
        extract_audio(silent, tmp_path / "o.wav")
    src = write(tmp_path / "in.wav", tone(100))
    with pytest.raises(SonicTraceError, match="overwrite"):
        extract_audio(src, src)
    with pytest.raises(SonicTraceError, match="upsampling"):
        extract_audio(src, tmp_path / "o.wav", rate=96000)
