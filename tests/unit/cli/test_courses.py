"""Provider fixtures must never become a public file import command."""

import pytest

from cyguide.cli import build_parser


@pytest.mark.fast
def test_provider_files_are_not_a_cli_command():
    parser = build_parser()
    assert "courses" not in parser.format_help()
    with pytest.raises(SystemExit) as exc:
        parser.parse_args(["courses", "example.json"])
    assert exc.value.code == 2
