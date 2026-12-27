"""CLI delivery of provider lessons without a workbench session."""

from pathlib import Path

import pytest

from cyguide.cli import EXIT_USAGE_ERROR, main

pytestmark = pytest.mark.fast


def test_reject_invalid_course_file(tmp_path: Path, capsys):
    path = tmp_path / "broken.json"
    path.write_text('{"name": "private lesson text"}', encoding="utf-8")

    assert main(["courses", str(path)]) == EXIT_USAGE_ERROR
    error = capsys.readouterr().err
    assert "broken.json" in error
    assert "private lesson text" not in error


def test_reject_duplicate_provider_files(capsys):
    provider = Path(__file__).resolve().parents[3] / "examples" / "courses" / "atlas.json"
    assert main(["courses", str(provider), str(provider)]) == EXIT_USAGE_ERROR
    assert "Duplicate provider ID" in capsys.readouterr().err
