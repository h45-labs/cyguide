"""Learning attempts and checkpoint graphs backed by Ether's store API."""

from uuid import UUID

from ether import GraphStore

_ACTIVE_ATTEMPT = "cyguide.learning.active"


async def learning_sandbox(store: GraphStore) -> tuple[str, str]:
    """Resume the selected attempt, falling back to the original singleton."""
    workspace, initial = await store.get_or_create_learning_sandbox()
    active = await store.get_notes(_ACTIVE_ATTEMPT, workspace)
    if active:
        session = await store.get_session(active)
        if session and session["workspace_id"] == workspace and session["status"] != "CLOSED":
            return workspace, active
    return workspace, initial


async def fresh_attempt(store: GraphStore, workspace_id: UUID | str | None) -> tuple[UUID, UUID]:
    """Keep the prior timeline intact and select a new attempt for subsequent launches."""
    workspace = str(workspace_id) if workspace_id else (await learning_sandbox(store))[0]
    session = await store.create_session(workspace, "Guided Session")
    await store.save_notes(_ACTIVE_ATTEMPT, workspace, session)
    return UUID(workspace), UUID(session)


async def export_checkpoint(store: GraphStore, session_id: UUID | str, path: str) -> int:
    """Export to an unused path and supply a count for CyGuide's checkpoint listing."""
    await store.export_session(str(session_id), path, redact_credentials=True)
    return len(await store.get_all_nodes(str(session_id)))


async def import_checkpoint(
    store: GraphStore, path: str, workspace_id: UUID | str | None, notes: str
) -> UUID:
    """Use the imported graph's identity for notes and subsequent execution."""
    workspace = str(workspace_id) if workspace_id else None
    session = await store.import_session(path, target_workspace_id=workspace)
    await store.save_notes("learning", session, notes)
    if workspace:
        await store.save_notes(_ACTIVE_ATTEMPT, workspace, session)
    return UUID(session)


async def initialized_store(path: str) -> GraphStore:
    store = GraphStore(path)
    try:
        await store.initialize()
    except BaseException:
        await store.close()
        raise
    return store
