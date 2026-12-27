"""CyGuide #48 restart contract for Ether #205, with a synthetic formatter."""

import asyncio
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import ether
import pytest
from ether import Ether

import cyguide
from cyguide.coordination.ether.evidence import recover_evidence
from cyguide.pedagogy.learning import LearningSession, ScanCompletedEvent

pytestmark = [
    pytest.mark.fast,
    pytest.mark.asyncio,
    pytest.mark.skipif(
        not hasattr(Ether, "recover_action_evidence"), reason="Requires Ether #204 wheel"
    ),
]
TARGET = "192.0.2.10"


async def test_zero_findings_recover_in_fresh_process(formatter, tmp_path):
    context, launch = formatter
    async with context as sdk:
        learning = LearningSession(
            sdk.store, sdk.registry, sdk.exec_session, session_id=sdk.session_id, caller=sdk.caller
        )
        learning.select_tool("formatter")
        events = [event async for event in learning.run_scan(TARGET)]
        result = next(event for event in events if isinstance(event, ScanCompletedEvent))
        assert result.findings_count == 0 and result.action_id
        session = sdk.session_id
        action = str(result.action_id)
    launch.assert_awaited_once()

    program = """
import asyncio, sys
from unittest.mock import patch

sys.path[:0] = sys.argv[1:3]
from ether import Ether
from cyguide.coordination.ether.evidence import recover_evidence

async def check(session, action):
    with patch("asyncio.create_subprocess_exec") as launch:
        async with Ether.open(
            db_path="store.db", data_dir=".", tools_dir="tools", session_id=session
        ) as sdk:
            evidence = await recover_evidence(sdk, session_id=session, action_id=action)
            assert evidence.state == "complete"
            assert evidence.manifest.session_id == session
            assert evidence.manifest.action_id == action
            assert evidence.manifest.completeness.complete
        launch.assert_not_called()

asyncio.run(check(*sys.argv[3:]))
"""
    # Keep the exact candidate packages under -I, including a wheel installed via --target.
    roots = [str(Path(package.__file__).resolve().parents[1]) for package in (ether, cyguide)]
    await asyncio.to_thread(
        subprocess.run,
        [sys.executable, "-I", "-c", program, *roots, session, action],
        cwd=tmp_path,
        env={"HOME": str(tmp_path)},
        check=True,
        timeout=30,
    )


async def test_failed_capture_keeps_verified_incomplete_manifest(formatter):
    context, launch = formatter
    launch.return_value.stdout.read.side_effect = [b"partial\n", OSError("read failed"), b""]
    async with context as sdk:
        result = await sdk.run("formatter", TARGET)
        assert result["code"] == "CAPTURE_FAILED"
        evidence = await recover_evidence(
            sdk, session_id=sdk.session_id, action_id=result["action_id"]
        )
        assert evidence.state == "incomplete"
        assert evidence.manifest is not None and not evidence.manifest.completeness.complete
    launch.assert_awaited_once()


async def test_missing_invalid_and_wrong_session(formatter):
    context, launch = formatter
    async with context as sdk:
        session = sdk.session_id
        missing = await recover_evidence(sdk, session_id=session, action_id=str(uuid4()))
        assert missing.state == "unavailable" and missing.manifest is None
        invalid = await recover_evidence(sdk, session_id=session, action_id="../invalid")
        assert invalid.state == "invalid" and invalid.manifest is None
        with pytest.raises(PermissionError):
            await recover_evidence(sdk, session_id=str(uuid4()), action_id=str(uuid4()))
    launch.assert_not_called()


async def test_recovery_uses_opened_caller(formatter, tmp_path):
    from ether.schemas.power import CallerIdentity, InterfaceType

    context, launch = formatter
    async with context as sdk:
        session = sdk.session_id
        action = (await sdk.run("formatter", TARGET))["action_id"]

    async with Ether.open(
        db_path=str(tmp_path / "store.db"),
        data_dir=str(tmp_path),
        tools_dir=str(tmp_path / "tools"),
        session_id=session,
        caller=CallerIdentity.unverified("fixture", interface=InterfaceType.SDK),
    ) as denied:
        with pytest.raises(ether.ActionValidationError):
            await recover_evidence(denied, session_id=session, action_id=action)
    launch.assert_awaited_once()


async def test_evidence_read_failure_is_unavailable(formatter, monkeypatch):
    context, launch = formatter

    async def unreadable(action_id, *, session_id):
        raise OSError("storage offline")

    async with context as sdk:
        monkeypatch.setattr(sdk, "recover_action_evidence", unreadable)
        evidence = await recover_evidence(sdk, session_id=sdk.session_id, action_id=str(uuid4()))
        assert evidence.state == "unavailable" and evidence.manifest is None
    launch.assert_not_called()
