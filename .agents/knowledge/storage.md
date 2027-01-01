# Domain Knowledge: Storage & Graph Persistence (Tier 2)

## 1. Persistence Seams & Facades
- **Unified Graph Store**: Graph database interactions are backed by `ether.GraphStore` (`ether-core`) and bridged through `cyguide/coordination/ether/persistence.py`, `WorkspaceRepository` (`cyguide/coordination/workspace_repository.py`), and `cyguide/coordination/checkpoints.py` (`cyguide/coordination/migrations.py` is a compatibility re-export shim).
- **No Direct UI SQLite Calls**: UI widgets (`cyguide/ui/`) and CLI modules (`cyguide/cli/`) must never import `sqlite3`/`aiosqlite` or invoke `db.execute()`. All mutations route through `PowerWorkspaceFacade` (`cyguide/coordination/power_facade.py`) or `LearningSession` (`cyguide/pedagogy/learning.py`).
- **Async Execution**: Never run synchronous, blocking SQLite calls directly on the Textual main thread or asyncio event loop. Disk queries and mutations run within dedicated threadpools or background workers.

## Batching and checkpoints

Prefer Ether's batch methods for bulk work. See [the benchmark criteria](invariants.md) for measured limits. Keep database operations outside Textual render paths.

Learning Mode can save personal lab state in a `.cyglab` file. Checkpoint metadata and `.cyglab` migration ownership belong to `cyguide/coordination/checkpoints.py` (`migrations.py` is a compatibility re-export shim). Graph export and import belong to Ether. See [storage](../../docs/developer/DATABASE.md) for migrations and notes scopes. Treat output and tutor text as sensitive. Use private staging and atomic replacement.
