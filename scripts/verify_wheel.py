"""Check an installed CyGuide wheel outside the checkout, with offline data."""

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
import asyncio
import importlib.metadata as metadata
import importlib.resources as resources
from importlib.util import find_spec
from pathlib import Path
import cyguide, ether
from cyguide.pedagogy.study import BundledStudySource, StudyCard, load_study_cards

for package, name in [(cyguide, "cyguide"), (ether, "ether-core")]:
    dist = metadata.distribution(name)
    expected = dist.locate_file(package.__name__ + "/__init__.py")
    print(name, dist.version, package.__file__, flush=True)
    assert Path(package.__file__).samefile(expected)
assert metadata.version("ether-core") == "0.1.5"
assert hasattr(ether.Ether, "recover_action_evidence")
assert find_spec("cyguide.engine") is None and find_spec("cyguide.schemas") is None
installed = metadata.files("cyguide")
installed_paths = {path.as_posix() for path in installed}
assert not any(path.parts[0] in {"content", "tests", "examples"} for path in installed)
assert not any(path.name in {"atlas.json", "birch.json"} for path in installed)
assert "cyguide/ui/style.css" not in installed_paths
assert "cyguide/ui/screens/learner_home.py" not in installed_paths

requires = metadata.requires("cyguide") or []
assert not any(req.strip().lower().startswith("pyperclip") for req in requires), (
    f"Unexpected pyperclip dependency in cyguide metadata: {requires}"
)

styles_dir = resources.files("cyguide").joinpath("ui", "styles")
stylesheets = sorted(item.name for item in styles_dir.iterdir() if item.name.endswith(".tcss"))
assert len(stylesheets) == 9, f"Expected 9 TCSS stylesheets in wheel, found {stylesheets}"

recipes_dir = resources.files("cyguide").joinpath("content", "recipes")
recipes = sorted(item.name for item in recipes_dir.iterdir() if item.name.endswith(".toml"))
assert len(recipes) >= 2, f"Expected bundled recipes in wheel, found {recipes}"

providers = asyncio.run(BundledStudySource().load())
lessons = [lesson for provider in providers for course in provider.courses for lesson in course.lessons]
assert len(lessons) == len(recipes), "Bundled study content is incomplete"

study_cards = load_study_cards()
assert len(study_cards) >= 11 and sum(map(len, study_cards.values())) >= 48
assert all(isinstance(card, StudyCard) for cards in study_cards.values() for card in cards)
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
        "integration/test_learn_catalogue.py",
        "unit/coordination/test_discovery.py",
    ):
        dest = root / fixture
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(TESTS / fixture, dest)
    # Expose synthetic course fixtures at the relative path expected by test_provider_lessons.
    courses = root / "fixtures" / "courses"
    courses.mkdir(parents=True, exist_ok=True)
    for course in (TESTS / "fixtures" / "courses").glob("*.json"):
        shutil.copy(course, courses / course.name)
    (root / "pytest.ini").write_text(
        "[pytest]\npythonpath = .\nasyncio_default_fixture_loop_scope = function\nmarkers =\n    fast\n    proof\n"
    )
    run("-m", "pytest", "-q", "-ra")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="cyguide-wheel-") as temp:
        verify(Path(temp))
