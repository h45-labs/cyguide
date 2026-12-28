"""Development-only preview. Run python -m examples.courses.preview from the checkout."""

from pathlib import Path
from tempfile import TemporaryDirectory

from cyguide.app import CyGuideApp
from cyguide.pedagogy.courses import Provider


class FictionalCourses:
    """Expose only the two checked-in examples to the Learning Mode preview."""

    async def load(self) -> tuple[Provider, ...]:
        return tuple(
            Provider.model_validate_json(Path(__file__).with_name(name).read_bytes())
            for name in ("atlas.json", "birch.json")
        )


if __name__ == "__main__":
    with TemporaryDirectory(prefix="cyguide-preview-") as directory:
        CyGuideApp(data_dir=directory, course_source=FictionalCourses()).run()
