"""Offline bundled study-recipe and defensive tool study-card loaders."""

import asyncio
import importlib.resources
import re
import tomllib
from importlib.resources.abc import Traversable
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from cyguide.pedagogy.courses import Course, Heading, Lesson, PlainText, Provider

_NUMBERED_PREFIX = re.compile(r"^(\d+)")


def _recipe_sort_key(filename: str) -> tuple[int, int, str]:
    match = _NUMBERED_PREFIX.match(filename)
    if match is None:
        return (1, 0, filename)
    return (0, int(match.group(1)), filename)


def _resolve_recipes_dir() -> Traversable:
    packaged = importlib.resources.files("cyguide").joinpath("content", "recipes")
    if packaged.is_dir():
        return packaged

    # An installed wheel must never pick up a sibling distribution's content.
    root = Path(__file__).resolve().parents[2]
    checkout = root.joinpath("content", "recipes")
    if (root / "pyproject.toml").is_file() and checkout.is_dir():
        return checkout
    raise FileNotFoundError("Bundled study recipes directory not found")


def _sorted_toml_entries(directory: Traversable) -> list[Traversable]:
    return sorted(
        (
            entry
            for entry in directory.iterdir()
            if entry.is_file() and entry.name.endswith(".toml")
        ),
        key=lambda entry: _recipe_sort_key(entry.name),
    )


def _load_recipe(entry: Traversable) -> Lesson:
    with entry.open("rb") as stream:
        data = tomllib.load(stream)
    if "tools" in data:
        raise ValueError(f"Study recipe {entry.name!r} must not define tools")
    return Lesson.model_validate(data)


class StudyCard(BaseModel):
    """Read-only defensive study card for a single tool."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: Heading
    description: PlainText


class _ToolStudyFile(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    recipes: tuple[StudyCard, ...]


def _load_tool_cards(entry: Traversable) -> tuple[StudyCard, ...]:
    with entry.open("rb") as stream:
        data = tomllib.load(stream)
    parsed = _ToolStudyFile.model_validate(data)
    if not parsed.recipes:
        raise ValueError(f"Study tool file {entry.name!r} must define at least one recipe")
    seen_names: set[str] = set()
    for card in parsed.recipes:
        if card.name in seen_names:
            raise ValueError(f"Duplicate study card name {card.name!r} in {entry.name!r}")
        seen_names.add(card.name)
    return parsed.recipes


def load_study_cards(tools_dir: Traversable | None = None) -> dict[str, tuple[StudyCard, ...]]:
    """Load read-only defensive tool study cards keyed by filename stem."""
    directory = tools_dir if tools_dir is not None else _resolve_recipes_dir().joinpath("tools")
    entries = _sorted_toml_entries(directory)
    if not entries:
        raise FileNotFoundError("No bundled tool recipes found")
    return {Path(entry.name).stem: _load_tool_cards(entry) for entry in entries}


class BundledStudySource:
    """Load data-only offline study recipes from TOML files into a single Provider."""

    def __init__(self, recipes_dir: Traversable | None = None) -> None:
        self._recipes_dir = recipes_dir

    def _load_sync(self) -> tuple[Provider, ...]:
        directory = self._recipes_dir if self._recipes_dir is not None else _resolve_recipes_dir()
        if not directory.is_dir():
            raise FileNotFoundError(f"Study recipes directory not found: {directory}")

        entries = _sorted_toml_entries(directory)
        if not entries:
            raise FileNotFoundError(f"No study recipe files found in: {directory}")

        lessons = tuple(_load_recipe(entry) for entry in entries)
        course = Course(
            id="study-recipes",
            title="Study recipes",
            description="Read backup events and verify a recovery timeline using offline exercises.",
            lessons=lessons,
        )
        provider = Provider(id="h45-labs", name="h45 Labs", courses=(course,))
        return (provider,)

    async def load(self) -> tuple[Provider, ...]:
        return await asyncio.to_thread(self._load_sync)
