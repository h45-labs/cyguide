"""Keyboard and layout proofs for the Learn catalogue."""

import pytest
from textual.widgets import Input, ListView

pytestmark = [pytest.mark.proof, pytest.mark.asyncio]


async def test_catalogue_resize_preserves_search_and_recovery(launched_app):
    app = launched_app
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("l", "w", "h", "o", "down")
        screen = app.screen
        listing = screen.query_one("#tool_list", ListView)
        search = screen.query_one("#search_input", Input)
        assert listing.highlighted_child.tool_name == "whois"
        for width, height in [(79, 24), (80, 23), (40, 16)]:
            await pilot.resize_terminal(width, height)
            await pilot.pause()
            assert "80" in str(screen.query_one("#catalogue_minimum").render())
            assert not screen.query_one("#browser_container").display
            await pilot.press("enter")
            assert app.screen is screen
        for width in (80, 109, 110, 132):
            await pilot.resize_terminal(width, 24 if width < 132 else 42)
            await pilot.pause()
            assert listing.has_focus
            assert search.value == "who"
            assert listing.highlighted_child.tool_name == "whois"
            assert listing.region.contains_region(listing.highlighted_child.region)
            assert screen.region.contains_region(screen.query_one("#start_lesson_btn").region)
        await pilot.resize_terminal(40, 16)
        await pilot.press("escape")
        assert app.screen is app.get_screen("home")


async def test_jump_between_categories_and_keep_selection_in_view(launched_app):
    async with launched_app.run_test(size=(80, 24)) as pilot:
        await pilot.press("l")
        screen = launched_app.screen
        listing = screen.query_one("#tool_list", ListView)
        first = listing.highlighted_child
        await pilot.press("ctrl+down")
        await pilot.pause()
        second = listing.highlighted_child
        assert second.manifest.meta.category != first.manifest.meta.category
        assert listing.region.contains_region(second.region)
        assert screen.inspector.active_tool == second.tool_name
        await pilot.press("ctrl+up")
        await pilot.pause()
        assert listing.highlighted_child is first
        assert listing.region.contains_region(first.region)


async def test_help_restores_catalogue_reading_position(launched_app):
    async with launched_app.run_test(size=(80, 24)) as pilot:
        await pilot.press("l")
        # Force overflow even when the default recipes fit on a single screen.
        preview = launched_app.screen.query_one("#inspector_desc_scroll")
        preview.styles.height = 6
        await pilot.press("tab", "down")
        screen = launched_app.screen
        overview = screen.query_one("#inspector_desc_scroll")
        await pilot.pause()
        assert overview.has_focus
        position = overview.scroll_y
        assert position > 0
        await pilot.press("f1")
        assert launched_app.screen is not screen
        await pilot.press("escape")
        await pilot.pause()
        assert launched_app.screen is screen
        assert overview.has_focus
        assert overview.scroll_y == position


async def test_no_matches_fit_and_cannot_open_an_old_selection(launched_app):
    async with launched_app.run_test(size=(80, 24)) as pilot:
        await pilot.press("l", "z", "z", "z", "z", "enter")
        screen = launched_app.screen
        assert screen is launched_app.get_screen("tool_browser")
        hint = screen.query_one(".no_tools_found")
        assert hint.parent.region.contains_region(hint.region)
        assert not screen.query_one("#inspector_action_bar").display
        await pilot.press("down", "right", "enter")
        assert launched_app.screen is screen
        await pilot.press("up", "ctrl+u")
        await pilot.pause()
        assert screen.query_one("#tool_list", ListView).highlighted_child is not None
        assert screen.query_one("#inspector_action_bar").display


async def test_bundled_recipes_are_readable_without_changing_command(launched_app, formatter):
    _, launch = formatter
    app = launched_app
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("l")
        catalogue = app.screen
        search = catalogue.query_one("#search_input", Input)
        search.value = "Domain Registrar"
        await pilot.pause()
        listing = catalogue.query_one("#tool_list", ListView)
        assert listing.highlighted_child.tool_name == "whois"
        assert "3 RECIPES" in str(catalogue.query_one("#inspector_recipes_card_title").render())
        assert len(catalogue.query(".inspector_recipe_row")) == 3
        await pilot.press("enter")
        await pilot.pause()
        lesson = app.screen
        assert len(lesson.query("#recipe_list > ListItem")) == 3
        assert len(lesson.query("#recipes_scroll .study_card")) == 3
        assert not lesson.query("#recipes_scroll Button")
        params = lesson.flag_editor.get_command_params()
        recipes = lesson.query_one("#recipe_list", ListView)
        assert recipes.index == 0
        recipes.focus()
        await pilot.press("down", "down", "enter")
        assert recipes.index == 2
        await pilot.pause()
        assert lesson.flag_editor.get_command_params() == params
        assert lesson.active_recipe_idx is None
        assert lesson.query_one("#recipes_scroll").scroll_y > 0
        assert lesson.query_one("#recipes_scroll").region.overlaps(
            lesson.query_one("#study_card_2").region
        )
        await pilot.press("escape")
        assert app.screen is catalogue
        assert search.value == "Domain Registrar"
        launch.assert_not_awaited()


async def test_recipe_completion_round_trip_and_restart(launched_app, formatter):
    from cyguide.app import CyGuideApp

    _, launch = formatter
    app = launched_app
    async with app.run_test(size=(132, 42)) as pilot:
        await pilot.press("l", "enter")
        lesson = app.screen
        sidebar = lesson.query_one("#recipe_list", ListView)
        before = lesson.flag_editor.get_command_params()
        await pilot.press("m")
        assert sidebar.has_focus and sidebar.index == 0
        assert "✓" in str(sidebar.highlighted_child.query_one(".recipe_name").render())
        assert "✓" in str(lesson.query_one("#study_card_0 .recipe_card_title").render())
        assert lesson.flag_editor.get_command_params() == before
        await pilot.press("escape")
        assert "1 complete" in str(app.screen.query_one("#inspector_recipes_card_title").render())
        assert "✓" in str(app.screen.query_one(".inspector_recipe_row_num").render())

    reopened = CyGuideApp(data_dir=app.data_dir, chooser_enabled=True, study_cards=app.study_cards)
    async with reopened.run_test(size=(80, 24)) as pilot:
        await pilot.press("l")
        assert "1 complete" in str(
            reopened.screen.query_one("#inspector_recipes_card_title").render()
        )
        await pilot.press("enter", "m", "escape")
        assert "complete" not in str(
            reopened.screen.query_one("#inspector_recipes_card_title").render()
        )
    launch.assert_not_awaited()


@pytest.mark.parametrize("width,height", [(80, 24), (187, 44)])
async def test_shared_catalogue_edges_and_alignment(launched_app, width, height):
    async with launched_app.run_test(size=(width, height)) as pilot:
        for key, title, rule in [
            ("l", "#inspector_title", "#inspector_recipes_card"),
            ("c", "#course_title", "#syllabus_heading"),
        ]:
            await pilot.press(key)
            await pilot.pause()
            screen = launched_app.screen
            sidebar = screen.query_one("#tool_catalog_pane").region
            search = screen.query_one("#search_bar").region
            divider = screen.query_one("#browser_sidebar_resizer").region
            assert (
                sidebar.y
                == divider.y
                == search.y
                == screen.query_one("#browser_header_bar").region.bottom
            )
            assert (
                sidebar.bottom == divider.bottom == screen.query_one("#catalogue_footer").region.y
            )
            assert search.x == sidebar.x == 0
            assert search.right == sidebar.right == divider.x
            assert screen.query_one("#search_input").region.y == screen.query_one(title).region.y
            assert screen.query_one(rule).region.x == divider.right
            assert screen.query_one(rule).region.right == width
            await pilot.press("escape")
            await pilot.pause()


async def test_catalogue_scrollbar_renders_flush_right(launched_app):
    async with launched_app.run_test(size=(80, 24)) as pilot:
        for key in ("l", "c"):
            await pilot.press(key)
            await pilot.pause()
            screen = launched_app.screen
            pane = screen.query_one("#tool_catalog_pane").region
            listing = screen.query_one("#tool_list", ListView)
            scrollbar = listing.vertical_scrollbar
            divider = screen.query_one("#browser_sidebar_resizer").region

            if key == "c" and not scrollbar.display:
                listing.styles.height = 2
                await pilot.pause()

            assert scrollbar.display
            assert scrollbar.region.width == 1
            assert scrollbar.region.right == listing.region.right == pane.right == divider.x

            strips = screen._compositor.render_strips(screen.size)
            rightmost_x = pane.right - 1
            rightmost_cells = [
                strips[y].text[rightmost_x]
                for y in range(scrollbar.region.y, scrollbar.region.bottom)
            ]
            assert "▐" in rightmost_cells
            assert "▌" not in rightmost_cells
            await pilot.press("escape")
            await pilot.pause()


async def test_tool_and_course_sidebar_completion_updates_on_return(launched_app, formatter):
    from cyguide.ui.screens.course_browser import CourseBrowserScreen, CourseRow
    from cyguide.ui.screens.tool_browser import ToolListItem

    _, launch = formatter
    app = launched_app
    async with app.run_test(size=(80, 24)) as pilot:
        # 1. Tool sidebar: whois has 3 bundled cards. Partial is unmarked; all 3 shows green ✓.
        await pilot.press("l")
        catalogue = app.screen
        search = catalogue.query_one("#search_input", Input)
        search.value = "Domain Registrar"
        await pilot.pause()

        await pilot.press("enter")
        await pilot.pause()
        # Mark first two cards -> still partial
        await pilot.press("m", "down", "m", "escape")
        await pilot.pause()
        assert app.screen is catalogue
        assert search.value == "Domain Registrar"
        whois_row = catalogue.query_one(ToolListItem)
        assert whois_row.tool_name == "whois"
        assert not whois_row.query(".catalogue_done_mark")

        # Open again and mark the 3rd card -> fully complete -> green ✓ on return
        await pilot.press("enter")
        await pilot.pause()
        await pilot.press("down", "down", "m", "escape")
        await pilot.pause()
        whois_row = catalogue.query_one(ToolListItem)
        mark = whois_row.query_one(".catalogue_done_mark")
        assert "✓" in str(mark.render())
        assert any(span.style == "#34d399" for span in mark.render().spans)

        # Undo one card -> green ✓ disappears on return
        await pilot.press("enter")
        await pilot.pause()
        await pilot.press("m", "escape")
        await pilot.pause()
        assert not catalogue.query_one(ToolListItem).query(".catalogue_done_mark")

        # 2. Course sidebar: restored CourseBook positions/completion + update on return
        book = await app.learning_session.open_courses()
        first_provider = book.providers[0]
        first_course = first_provider.courses[0]
        book.select_provider(first_provider.id)
        book.select_course(first_course.id)
        # Complete all but the last lesson to test restored partial position
        for lesson in first_course.lessons[:-1]:
            book.select_lesson(lesson.id)
            book.toggle_complete()
        book.select_lesson(first_course.lessons[-1].id)

        await pilot.press("escape", "c")
        await pilot.pause()
        course_screen = app.screen
        assert isinstance(course_screen, CourseBrowserScreen)
        # Restored partial course is selected, in "In progress", and unmarked
        rows = list(course_screen.query(CourseRow))
        assert rows
        assert not rows[0].query(".catalogue_done_mark")
        assert "Resume lesson" in str(course_screen.query_one("#open_lesson").label)

        # Open restored lesson, mark it complete, return -> green ✓ appears
        await pilot.press("enter")
        await pilot.pause()
        await pilot.press("m", "escape")
        await pilot.pause()
        assert app.screen is course_screen
        completed_row = next(
            r for r in course_screen.query(CourseRow) if r.course.id == first_course.id
        )
        course_mark = completed_row.query_one(".catalogue_done_mark")
        assert "✓" in str(course_mark.render())
        assert any(span.style == "#34d399" for span in course_mark.render().spans)

        # Labels remain aligned and scrollbar flush right
        label_xs = {
            r.query_one(".tool_name_label").region.x for r in course_screen.query(CourseRow)
        }
        assert len(label_xs) == 1

        # Undo lesson -> green ✓ disappears on return
        await pilot.press("enter")
        await pilot.pause()
        await pilot.press("m", "escape")
        await pilot.pause()
        undone_row = next(
            r for r in course_screen.query(CourseRow) if r.course.id == first_course.id
        )
        assert not undone_row.query(".catalogue_done_mark")
    launch.assert_not_awaited()
