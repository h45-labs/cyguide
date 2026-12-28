"""Check an installed CyGuide wheel outside the checkout, with synthetic data only."""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

TESTS = Path(__file__).resolve().parents[1] / "tests"


def verify(root: Path) -> None:
    env = {
        "HOME": str(root),
        "PATH": str(Path(sys.executable).parent),
        "CYGUIDE_DATA_DIR": str(root / ".cyguide"),
        "ETHER_DATA_DIR": str(root / ".ether"),
    }

    def run(*args: str, capture: bool = False) -> str:
        return (
            subprocess.run(
                [sys.executable, "-I", *args],
                cwd=root,
                env=env,
                text=True,
                stdout=subprocess.PIPE if capture else None,
                check=True,
            ).stdout
            or ""
        )

    run(
        "-c",
        """
import importlib.metadata as metadata
from importlib.util import find_spec
from pathlib import Path
import cyguide, ether

for package, name in [(cyguide, "cyguide"), (ether, "ether-core")]:
    dist = metadata.distribution(name)
    expected = dist.locate_file(package.__name__ + "/__init__.py")
    print(name, dist.version, package.__file__, flush=True)
    assert Path(package.__file__).samefile(expected)
assert metadata.version("ether-core") == "0.1.5"
assert hasattr(ether.Ether, "recover_action_evidence")
assert find_spec("cyguide.engine") is None and find_spec("cyguide.schemas") is None
""",
    )
    run("-m", "cyguide", "--help", capture=True)
    diagnostics = json.loads(run("-m", "cyguide", "doctor", "--json", capture=True))
    if not {"checks", "system_info", "tool_counts", "healthy"} <= diagnostics.keys():
        raise RuntimeError("Incomplete doctor report")

    for fixture in (
        "integration/conftest.py",
        "integration/test_invocation_contract.py",
        "integration/test_evidence_recovery.py",
        "integration/test_tui_workflow_proof.py",
        "integration/test_provider_lessons.py",
        "unit/coordination/test_discovery.py",
    ):
        shutil.copy(TESTS / fixture, root)
    # Expose the development source to tests without importing the checkout's client.
    examples = root / "examples" / "courses"
    examples.mkdir(parents=True)
    for name in ("preview.py", "atlas.json", "birch.json"):
        shutil.copy(TESTS.parent / "examples" / "courses" / name, examples)
    (root / "pytest.ini").write_text(
        "[pytest]\npythonpath = .\nasyncio_default_fixture_loop_scope = function\nmarkers =\n    fast\n    proof\n"
    )
    run("-m", "pytest", "-q", "-ra")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="cyguide-wheel-") as temp:
        verify(Path(temp))
