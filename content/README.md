# Learning content

Run `cyg` and press **C** from Home to browse Courses (in Learning Mode, **Ctrl+O** loads a checkpoint). Press **Enter** to read the bundled exercises.
They work offline. Each exercise asks the reader to interpret a record and
includes a worked answer. The reader never prepares a command.

## Tool recipes in Learn

The [tool files](recipes/tools/) contain 48 read-only cards for 11 tools.
They follow the order of the historical recipes from the parent of
`d79f935`. Titles and guidance are adapted from the original names and
remediation notes. These cards have no command settings.

Open **Learn**, search for **Domain Registrar**, open **whois** and
press **Enter** on a recipe to bring its guidance into view.
The separate **Courses** reader still holds the two longer exercises.

To add a card, open the TOML file named after the registered tool.
Add a `[[recipes]]` table with a unique single-line `name` and a plain-text
`description`. File order controls display order. Keep the name short enough
to distinguish in the sidebar. Update the [inventory test](../tests/unit/pedagogy/test_study.py)
and run the [catalogue tests](../tests/integration/test_learn_catalogue.py).
If a tool already supplies workflow recipes, those take precedence.

## Add a Courses exercise

1. Copy [Reading Backup Events](recipes/01_reading_backup_events.toml) into
   the same directory. Start the new filename with its order, for example
   `03_reviewing_a_handover.toml`. The loader sorts numeric prefixes first,
   then breaks ties by filename.
2. Give the exercise a stable, unique `id` using letters, digits, dots,
   underscores or hyphens. Start with a letter or digit. Write a single-line
   `title` and a plain-text `body` in UTF-8. These are the only three fields.
   Keep examples readable at 80 columns. Use short lines for aligned records.
3. Include a question and a worked answer. Make clear what the evidence
   supports and what the reader still needs to check.
4. From the repository root, run
   `.venv/bin/python -m pytest -q tests/unit/pedagogy/test_study.py tests/integration/test_provider_lessons.py`.
   Open the exercise at 80 × 24 and check the last line with **End**.

## Content ownership

The reader loads the top-level TOML files in [recipes](recipes/) as [lessons](../docs/developer/ARCHITECTURE.md#local-courses).
Tool recipes that supply arguments remain separate from these readings.

When the course phase begins, keep each course under
`courses/<course-id>/` with its own index and ordered `modules/`.
Keep an image beside its lesson in the module’s `assets/` directory.
Move it to the course’s `assets/` only when multiple modules share it.
Reserve `content/assets/` for media shared across courses. The repository’s
top-level `assets/` holds project screenshots and branding.

Course modules, media rendering and external content imports are future work.
