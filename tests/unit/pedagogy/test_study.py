"""Tests for BundledStudySource and offline study recipes."""

import importlib.resources
from pathlib import Path

import pytest

from cyguide.pedagogy.learning import LearningSession
from cyguide.pedagogy.study import BundledStudySource, StudyCard, load_study_cards

pytestmark = pytest.mark.fast


@pytest.mark.asyncio
async def test_bundled_study_source_loads_ordered_source_recipes():
    source = BundledStudySource()
    providers = await source.load()

    assert len(providers) == 1
    provider = providers[0]
    assert provider.id == "h45-labs"
    assert provider.name == "h45 Labs"

    assert len(provider.courses) == 1
    course = provider.courses[0]
    assert course.id == "study-recipes"
    assert course.title == "Study recipes"

    assert tuple(lesson.id for lesson in course.lessons[:2]) == (
        "reading-backup-events",
        "verifying-recovery-timeline",
    )
    assert tuple(lesson.title for lesson in course.lessons[:2]) == (
        "Reading Backup Events",
        "Verifying a Recovery Timeline",
    )
    for lesson in course.lessons:
        assert lesson.tools == ()
        assert "Worked Answers" in lesson.body
    assert len(course.lessons[1].body) > len(course.lessons[0].body)


@pytest.mark.asyncio
async def test_bundled_study_source_works_with_learning_session():
    session = LearningSession(
        store=None,
        registry=None,
        execution=None,
        course_source=BundledStudySource(),
    )
    book = await session.open_courses()
    assert book.provider.name == "h45 Labs"
    assert book.course.title == "Study recipes"
    assert book.lesson.id == "reading-backup-events"
    book.select_lesson("verifying-recovery-timeline")
    assert book.lesson.title == "Verifying a Recovery Timeline"


@pytest.mark.asyncio
async def test_orders_recipes_numerically_by_filename(tmp_path: Path):
    (tmp_path / "10_tenth.toml").write_text(
        'id = "tenth"\ntitle = "Tenth"\nbody = "Body 10"\n', encoding="utf-8"
    )
    (tmp_path / "2_second.toml").write_text(
        'id = "second"\ntitle = "Second"\nbody = "Body 2"\n', encoding="utf-8"
    )
    (tmp_path / "01_first.toml").write_text(
        'id = "first"\ntitle = "First"\nbody = "Body 1"\n', encoding="utf-8"
    )
    (tmp_path / "README.txt").write_text("ignored", encoding="utf-8")

    providers = await BundledStudySource(recipes_dir=tmp_path).load()
    lessons = providers[0].courses[0].lessons
    assert tuple(lesson.id for lesson in lessons) == ("first", "second", "tenth")


@pytest.mark.asyncio
async def test_loads_from_packaged_importlib_resources_when_available(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    packaged_recipes = tmp_path / "pkg" / "content" / "recipes"
    packaged_recipes.mkdir(parents=True)
    (packaged_recipes / "01_packaged.toml").write_text(
        'id = "packaged-lesson"\ntitle = "Packaged Lesson"\nbody = "Offline packaged text."\n',
        encoding="utf-8",
    )

    monkeypatch.setattr(
        importlib.resources,
        "files",
        lambda package: tmp_path / "pkg" if package == "cyguide" else tmp_path / "missing",
    )

    providers = await BundledStudySource().load()
    lessons = providers[0].courses[0].lessons
    assert len(lessons) == 1
    assert lessons[0].id == "packaged-lesson"
    assert lessons[0].title == "Packaged Lesson"


@pytest.mark.asyncio
async def test_missing_or_empty_directory_raises_oserror(tmp_path: Path):
    missing = tmp_path / "does-not-exist"
    with pytest.raises(OSError):
        await BundledStudySource(recipes_dir=missing).load()

    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(OSError):
        await BundledStudySource(recipes_dir=empty).load()


@pytest.mark.asyncio
async def test_duplicate_lesson_ids_raise_valueerror(tmp_path: Path):
    (tmp_path / "01_a.toml").write_text(
        'id = "dup-id"\ntitle = "First"\nbody = "Body A"\n', encoding="utf-8"
    )
    (tmp_path / "02_b.toml").write_text(
        'id = "dup-id"\ntitle = "Second"\nbody = "Body B"\n', encoding="utf-8"
    )

    with pytest.raises(ValueError, match="Duplicate lesson ID"):
        await BundledStudySource(recipes_dir=tmp_path).load()


@pytest.mark.parametrize(
    "content",
    [
        "not valid toml [[[",
        'id = "missing-body"\ntitle = "Only Title"\n',
        'id = "has-tools"\ntitle = "Tools"\nbody = "Text"\ntools = ["nmap"]\n',
        'id = "has-cmd"\ntitle = "Cmd"\nbody = "Text"\ncommand = "echo hi"\n',
        'id = "../bad-id"\ntitle = "Bad ID"\nbody = "Text"\n',
        'id = "bad-title"\ntitle = "Line1\\nLine2"\nbody = "Text"\n',
        'id = "bad-body"\ntitle = "Good"\nbody = "   \\n  "\n',
        'id = "ctrl-body"\ntitle = "Good"\nbody = "hello\\u001b[2J"\n',
        'id = "non-str"\ntitle = 123\nbody = "Text"\n',
    ],
)
@pytest.mark.asyncio
async def test_malformed_recipe_data_raises_valueerror(tmp_path: Path, content: str):
    (tmp_path / "01_bad.toml").write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        await BundledStudySource(recipes_dir=tmp_path).load()


@pytest.mark.asyncio
async def test_invalid_utf8_recipe_raises_valueerror(tmp_path: Path):
    (tmp_path / "01_binary.toml").write_bytes(b"\xff\xfe\x00\x00")
    with pytest.raises(ValueError):
        await BundledStudySource(recipes_dir=tmp_path).load()


def test_load_study_cards_loads_by_stem_and_preserves_numeric_order(tmp_path: Path):
    (tmp_path / "nmap.toml").write_text(
        "\n".join(
            [
                "[[recipes]]",
                'name = "1. Check service exposure"',
                'description = "Confirm which ports are intentionally reachable."',
                "",
                "[[recipes]]",
                'name = "2. Verify host scope"',
                'description = "Match findings against authorized subnet ranges."',
                "",
                "[[recipes]]",
                'name = "10. Review baseline drift"',
                'description = "Compare open services against the prior snapshot."',
                "",
            ]
        ),
        encoding="utf-8",
    )
    (tmp_path / "ss.toml").write_text(
        '[[recipes]]\nname = "1. Inspect sockets"\ndescription = "Check local bindings."\n',
        encoding="utf-8",
    )
    (tmp_path / "README.md").write_text("ignored", encoding="utf-8")

    cards = load_study_cards(tools_dir=tmp_path)
    assert set(cards.keys()) == {"nmap", "ss"}
    assert isinstance(cards["nmap"], tuple)
    assert all(isinstance(card, StudyCard) for card in cards["nmap"])
    assert [card.name for card in cards["nmap"]] == [
        "1. Check service exposure",
        "2. Verify host scope",
        "10. Review baseline drift",
    ]
    assert cards["ss"] == (
        StudyCard(name="1. Inspect sockets", description="Check local bindings."),
    )


def test_load_study_cards_from_packaged_importlib_resources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    packaged_tools = tmp_path / "pkg" / "content" / "recipes" / "tools"
    packaged_tools.mkdir(parents=True)
    (packaged_tools / "tcpdump.toml").write_text(
        '[[recipes]]\nname = "1. Read headers"\ndescription = "Focus on packet metadata."\n',
        encoding="utf-8",
    )

    monkeypatch.setattr(
        importlib.resources,
        "files",
        lambda package: tmp_path / "pkg" if package == "cyguide" else tmp_path / "missing",
    )

    cards = load_study_cards()
    assert cards == {
        "tcpdump": (StudyCard(name="1. Read headers", description="Focus on packet metadata."),)
    }


def test_load_study_cards_rejects_duplicate_names_within_file(tmp_path: Path):
    (tmp_path / "dup.toml").write_text(
        "\n".join(
            [
                "[[recipes]]",
                'name = "Same Name"',
                'description = "First description."',
                "",
                "[[recipes]]",
                'name = "Same Name"',
                'description = "Second description."',
                "",
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Duplicate study card name"):
        load_study_cards(tools_dir=tmp_path)


def test_load_study_cards_missing_or_empty_explicit_dir_raises_oserror(tmp_path: Path):
    with pytest.raises(OSError):
        load_study_cards(tools_dir=tmp_path / "missing")

    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(OSError):
        load_study_cards(tools_dir=empty)


@pytest.mark.parametrize(
    "content",
    [
        "not valid toml [[[",
        'title = "missing-recipes"\n',
        "recipes = []\n",
        'extra = "bad"\n[[recipes]]\nname = "A"\ndescription = "B"\n',
        '[[recipes]]\nname = "Only Name"\n',
        '[[recipes]]\ndescription = "Only Description"\n',
        '[[recipes]]\nname = "A"\ndescription = "B"\ncommand = "formatter --label"\n',
        '[[recipes]]\nname = "A"\ndescription = "B"\nflags = ["--label"]\n',
        '[[recipes]]\nname = "A"\ndescription = "B"\ntools = ["nmap"]\n',
        '[[recipes]]\nname = "Line1\\nLine2"\ndescription = "B"\n',
        '[[recipes]]\nname = "   "\ndescription = "B"\n',
        '[[recipes]]\nname = "A"\ndescription = "   \\n  "\n',
        '[[recipes]]\nname = "A"\ndescription = "hello\\u001b[2J"\n',
        '[[recipes]]\nname = 123\ndescription = "B"\n',
    ],
)
def test_load_study_cards_malformed_or_forbidden_fields_raises_valueerror(
    tmp_path: Path, content: str
):
    (tmp_path / "bad.toml").write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        load_study_cards(tools_dir=tmp_path)


def test_load_study_cards_invalid_utf8_raises_valueerror(tmp_path: Path):
    (tmp_path / "binary.toml").write_bytes(b"\xff\xfe\x00\x00")
    with pytest.raises(ValueError):
        load_study_cards(tools_dir=tmp_path)


def test_bundled_tool_recipe_inventory():
    cards = load_study_cards()
    assert {name: len(entries) for name, entries in cards.items()} == {
        "dnspython": 6,
        "ffuf": 5,
        "gobuster": 4,
        "netexec": 3,
        "nikto": 4,
        "nmap": 7,
        "nuclei": 5,
        "searchsploit": 4,
        "sqlmap": 3,
        "subfinder": 4,
        "whois": 3,
    }
