"""Read retained evidence through an already authorized Ether context."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from ether import ActionValidationError, Ether

if TYPE_CHECKING:
    from ether.common.evidence import EvidenceManifest


@dataclass(frozen=True, slots=True)
class RecoveredEvidence:
    state: Literal["complete", "incomplete", "unavailable", "invalid"]
    manifest: EvidenceManifest | None = None


async def recover_evidence(sdk: Ether, *, session_id: str, action_id: str) -> RecoveredEvidence:
    """Use the opened caller's READ permission and return only SDK-verified manifests."""
    try:
        manifest = await sdk.recover_action_evidence(action_id, session_id=session_id)
    except (PermissionError, ActionValidationError):
        # In particular, a session mismatch is a PermissionError (also an OSError).
        raise
    except ValueError:
        return RecoveredEvidence("invalid")
    except OSError:
        return RecoveredEvidence("unavailable")

    if manifest is None:
        return RecoveredEvidence("unavailable")
    return RecoveredEvidence(
        "complete" if manifest.completeness.complete else "incomplete", manifest
    )
