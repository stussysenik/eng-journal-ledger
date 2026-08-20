"""Export tests. Run: `python -m pytest tests/`.

An artifact either landed on disk or it did not. Headless Chrome's exit status
is not that question's answer — it routinely writes the file and then hangs —
so these pin the two ways that confusion goes wrong: reporting a written file
as missing, and reporting a stale file as freshly written.
"""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tui import export  # noqa: E402


def _chrome_that(behaviour, tmp_path):
    """A fake subprocess.run standing in for headless Chrome."""
    def fake(cmd, **kw):
        dest = next(a.split("=", 1)[1] for a in cmd if a.startswith(("--screenshot=",
                                                                    "--print-to-pdf=")))
        return behaviour(Path(dest))
    return fake


def test_a_written_artifact_counts_even_when_chrome_never_exits(monkeypatch, tmp_path):
    """The defect this guards: Chrome rendered the PNG and PDF, then hung. The
    timeout was treated as failure, so a run that produced both artifacts
    reported both as missing."""
    def renders_then_hangs(dest):
        dest.write_bytes(b"PNGDATA")
        raise subprocess.TimeoutExpired(cmd="chrome", timeout=export.RENDER_TIMEOUT)

    monkeypatch.setattr(subprocess, "run", _chrome_that(renders_then_hangs, tmp_path))
    dest = tmp_path / "journal.png"
    assert export._render("chrome", tmp_path / "journal.html", "--screenshot", dest) is True
    assert dest.read_bytes() == b"PNGDATA"


def test_a_stale_artifact_is_never_reported_as_this_runs_output(monkeypatch, tmp_path):
    """The inverse defect: a previous run's file sitting in out/ would satisfy
    the exists-and-non-empty check and pass as fresh."""
    def writes_nothing(dest):
        return subprocess.CompletedProcess(args=[], returncode=1)

    dest = tmp_path / "journal.pdf"
    dest.write_bytes(b"YESTERDAYS PDF")
    monkeypatch.setattr(subprocess, "run", _chrome_that(writes_nothing, tmp_path))

    assert export._render("chrome", tmp_path / "journal.html", "--print-to-pdf", dest) is False
    assert not dest.exists()          # cleared, so nothing can masquerade as current


def test_an_empty_file_is_a_failure_not_an_artifact(monkeypatch, tmp_path):
    def writes_empty(dest):
        dest.write_bytes(b"")
        return subprocess.CompletedProcess(args=[], returncode=0)

    monkeypatch.setattr(subprocess, "run", _chrome_that(writes_empty, tmp_path))
    dest = tmp_path / "journal.png"
    assert export._render("chrome", tmp_path / "journal.html", "--screenshot", dest) is False
