import hashlib

from scripts import run_real_audio as runner
from sonictrace.cli import write_demo


def test_missing_and_altered_files_are_never_analysed(tmp_path):
    (tmp_path / "Jet_airliner_overhead.wav").write_bytes(b"something else")
    propeller = tmp_path / "Propeller_plane_and_birds_singing.ogg"
    propeller.write_bytes(b"wrong recording")
    rows = {r["file"]: r for r in runner.run(tmp_path, tmp_path / "out")}
    assert "SHA-1" in rows["Jet_airliner_overhead.wav"]["status"]
    assert rows["Highway_from_bridge_center.ogg"]["status"] == "not run: file missing"
    assert rows[propeller.name]["role"] == "aircraft"
    assert "SHA-1" in rows[propeller.name]["status"]
    assert not any("traces" in r for r in rows.values())


def test_verified_file_is_analysed(tmp_path, monkeypatch):
    path = tmp_path / "known.wav"
    write_demo(path)
    sha1 = hashlib.sha1(path.read_bytes()).hexdigest()
    monkeypatch.setattr(runner, "RECORDINGS",
                        {"known.wav": {"role": "test", "url": "", "sha1": sha1}})
    row, = runner.run(tmp_path, tmp_path / "out")
    assert row["status"] == "analysed" and row["traces"]


def test_fragmentation_counts_pieces_and_copies(tmp_path):
    rows = ["trace_id,time_s,frequency_hz,snr_db"]
    for i, (start, stop, hz) in enumerate([(0, 10, 100), (12, 20, 101), (0, 10, 300), (5, 15, 302)]):
        rows += [f"{i},{t / 4},{hz},10" for t in range(start * 4, stop * 4 + 1)]
    path = tmp_path / "t.csv"
    path.write_text("\n".join(rows) + "\n")
    assert runner.fragmentation(path) == {"continued": 1, "parallel": 1}
