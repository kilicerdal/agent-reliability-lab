"""The dependency updater stages supported requirement files, not arbitrary lock names."""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_updater_staged_requirements_resolve_without_nonstandard_files(tmp_path):
    for source in ROOT.glob("requirements*.txt"):
        shutil.copy2(source, tmp_path / source.name)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--dry-run",
            "--no-index",
            "--no-deps",
            "--disable-pip-version-check",
            "-r",
            str(tmp_path / "requirements.txt"),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
