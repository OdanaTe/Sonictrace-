"""Run the Colab notebook's own cells outside Colab.

Only Google's parts are replaced: the secret store, the upload button and the
download button. Cloning, installing and analysing are real. Needs IPython, a
GITHUB_TOKEN variable and a writable /content. Used by CI:
    python scripts/check_notebook.py
"""

import json
import os
import sys
import types
from pathlib import Path

import numpy as np
from IPython.core.interactiveshell import InteractiveShell
from scipy.io import wavfile

NOTEBOOK = Path(__file__).resolve().parent.parent / "notebooks/SonicTrace_Colab.ipynb"


def upload():
    """Stand-in for the upload button: a steady 100 Hz tone in noise."""
    t = np.arange(30 * 8000) / 8000
    x = np.sin(2 * np.pi * 100 * t) + np.random.default_rng(0).normal(0, 1, t.size)
    wavfile.write("phone clip.wav", 8000, (0.1 * x).astype(np.float32))
    return {"phone clip.wav": b""}


def main():
    downloads = []
    colab = types.ModuleType("google.colab")
    colab.userdata = types.SimpleNamespace(get=lambda name: os.environ[name])
    colab.files = types.SimpleNamespace(upload=upload, download=downloads.append)
    sys.modules["google.colab"] = colab
    shell = InteractiveShell.instance()
    for cell in json.loads(NOTEBOOK.read_text())["cells"]:
        if cell["cell_type"] == "code":
            shell.run_cell("".join(cell["source"])).raise_error()
    report = json.loads(Path("outputs/phone clip/report.json").read_text())
    assert [t["shape"] for t in report["traces"]] == ["stationary"], report["traces"]
    assert downloads == ["results.zip"] and Path("results.zip").is_file()
    print("Notebook cells ran correctly (Google functions were stand-ins).")


if __name__ == "__main__":
    main()
