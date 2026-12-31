"""Unit tests for CyGuide CLI parser, router, and context."""

import os

import pytest

from cyguide.cli.context import CliContext
from cyguide.cli.router import build_parser


def test_cli_parser_build():
    """Verify that build_parser constructs all domain subparsers."""
    parser = build_parser()
    assert parser.prog == "cyg"
    subparsers_action = next(a for a in parser._actions if a.dest == "subcommand")
    choices = subparsers_action.choices
    assert "session" in choices
    assert "workspace" in choices
    assert "tool" in choices
    assert "doctor" in choices
    assert "lab" in choices


def test_cli_context_from_args():
    """Verify CliContext resolution and environment variable defaults."""
    parser = build_parser()
    args = parser.parse_args(["--data-dir", "/tmp/custom_data", "doctor", "--json"])
    context = CliContext.from_args(args)

    assert context.data_dir == "/tmp/custom_data"
    assert context.db_path == "/tmp/custom_data/cyguide.db"
    assert context.is_json is True
    assert context.verbose is False


def test_cli_context_offline_flag(monkeypatch):
    """Verify --offline flag sets environment flags."""
    parser = build_parser()
    args = parser.parse_args(["--offline", "doctor"])
    context = CliContext.from_args(args)

    assert context.offline is True
    assert os.environ.get("CYGUIDE_OFFLINE") == "1"
    assert os.environ.get("CYGUIDE_NO_AI") == "1"


def test_cli_unknown_subcommand_handling():
    """Verify parser rejects unregistered commands with standard usage error."""
    parser = build_parser()
    with pytest.raises(SystemExit) as exc:
        parser.parse_args(["unknown-cmd"])
    assert exc.value.code != 0


def test_cli_main_does_not_load_dotenv_into_os_environ(tmp_path, monkeypatch):
    """Regression: cyguide.cli.router.main() must not mutate os.environ from a cwd .env."""
    from cyguide.cli import router

    monkeypatch.delenv("CYGUIDE_API_KEY", raising=False)
    (tmp_path / ".env").write_text("CYGUIDE_API_KEY=dotenv_cli_secret\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    async def fake_handle_doctor(_args, _context):
        return 0

    monkeypatch.setattr(router, "handle_doctor", fake_handle_doctor)

    data_dir = tmp_path / "cyguide_data"
    rc = router.main(["--data-dir", str(data_dir), "doctor", "--json"])
    assert rc == 0
    assert "CYGUIDE_API_KEY" not in os.environ


def test_cli_doctor_help_describes_actual_checks():
    """Verify doctor help and root examples describe actual checks without wordlists."""
    parser = build_parser()
    root_help = " ".join(parser.format_help().lower().split())
    assert "wordlists" not in root_help
    assert "optional ai backends" in root_help

    subparsers_action = next(a for a in parser._actions if a.dest == "subcommand")
    doctor_help = " ".join(subparsers_action.choices["doctor"].format_help().lower().split())
    assert "wordlists" not in doctor_help
    assert "logs" in doctor_help
    assert "database" in doctor_help
    assert "ai backends" in doctor_help
