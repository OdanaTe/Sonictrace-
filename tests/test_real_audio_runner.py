import hashlib

from scripts import run_real_audio as runner
from sonictrace.cli import write_demo


def test_missing_and_altered_files_are_never_analysed(tmp_path):
    (tmp_path / "Jet_airliner_overhead.wav").write_bytes(b"something else")
    rows = {r["file"]: r for r in runner.run(tmp_path, tmp_path / "out")}
    assert "SHA-1" in rows["Jet_airliner_overhead.wav"]["status"]
    assert rows["Highway_from_bridge_center.ogg"]["status"] == "not run: file missing"
    assert not any("traces" in r for r in rows.values())


def test_verified_file_is_analysed(tmp_path, monkeypatch):
    path = tmp_path / "known.wav"
    write_demo(path)
    sha1 = hashlib.sha1(path.read_bytes()).hexdigest()
    monkeypatch.setattr(runner, "RECORDINGS",
                        {"known.wav": {"role": "test", "url": "", "sha1": sha1}})
    row, = runner.run(tmp_path, tmp_path / "out")
    assert row["status"] == "analysed" and row["traces"]
