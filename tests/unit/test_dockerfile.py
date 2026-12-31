"""Static regression checks for the CyGuide Dockerfile and build context."""

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.fast

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DOCKERFILE = REPO_ROOT / "Dockerfile"
DOCKERIGNORE = REPO_ROOT / ".dockerignore"


def _dockerfile_text() -> str:
    return DOCKERFILE.read_text(encoding="utf-8")


def test_dockerfile_copies_bundled_content_and_context_keeps_it():
    """Bundled content/recipes required by pyproject.toml must be copied and not ignored."""
    text = _dockerfile_text()
    assert re.search(r"^\s*COPY\s+content/\s+content/\s*$", text, re.MULTILINE)

    ignore_lines = {
        line.strip().rstrip("/")
        for line in DOCKERIGNORE.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    assert "content" not in ignore_lines
    assert "content/recipes" not in ignore_lines


def test_dockerfile_pins_git_clones_and_verifies_binary_checksums():
    """External git repositories and release archives must be pinned and verified."""
    text = _dockerfile_text()
    assert "git clone" not in text
    assert re.search(r"ARG\s+NIKTO_COMMIT=[0-9a-f]{40}", text)
    assert re.search(r"ARG\s+EXPLOITDB_COMMIT=[0-9a-f]{40}", text)
    assert text.count("sha256sum -c -") >= 2
    assert "SUBFINDER_SHA256_AMD64" in text
    assert "SUBFINDER_SHA256_ARM64" in text
    assert "NUCLEI_SHA256_AMD64" in text
    assert "NUCLEI_SHA256_ARM64" in text


def test_dockerfile_runs_as_non_root_user_with_owned_data_dir():
    """Container must drop root privileges and point CYGUIDE_DATA_DIR to a user-owned path."""
    text = _dockerfile_text()
    assert "CYGUIDE_DATA_DIR=/root" not in text
    assert "/root/.cyguide" not in text
    assert re.search(r"^\s*USER\s+(?!root\b)\S+", text, re.MULTILINE)
    assert "CYGUIDE_DATA_DIR=/home/cyguide/.cyguide" in text
    assert "chown -R cyguide:cyguide" in text
