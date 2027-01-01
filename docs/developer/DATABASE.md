# CyGuide Database Architecture & Storage Specification

This document specifies CyGuide's local persistence, `.cyglab` checkpoint schema, and how CyGuide integrates with upstream `ether-core` (`ether.graph.store.GraphStore`).

> [!NOTE]
> The pinned development checkout uses `ether-core==0.1.5`. This page covers **personal storage**. Keep secrets out of session databases, logs, caches and exports.

---

## 1. Architectural Overview & Ownership Boundaries

CyGuide delegates investigation graph and event-log storage to upstream `ether-core`, while owning application paths, user preferences, `.cyglab` learning checkpoints, and repository-level lifecycle rules.

```text
┌──────────────────────────────────────────────────────────────────────────┐
│                             CyGuide Runtime                              │
├───────────────────────┬──────────────────────────────────────────────────┤
│ Local App Persistence │ paths.py, PreferencesStore (settings/scratchpad) │
│ Repository & Pedagogy │ WorkspaceRepository, persistence.py, Learning    │
│ Checkpoint Migrations │ checkpoints.py: migrate_checkpoint_schema() (.cyglab)│
├───────────────────────┴──────────────────────────────────────────────────┤
│                        Upstream Ether (ether-core)                       │
├───────────────────────┬──────────────────────────────────────────────────┤
│ GraphStore & Timeline │ ether.graph.store.GraphStore, .timeline          │
│ Finding Schemas       │ ether.schemas (23 BaseFinding models + PIKs)     │
│ SQLite Storage Layer  │ WAL-mode SQLite via aiosqlite + WriteQueue       │
│ Portability Subsystem │ ATTACH/DETACH session export/import              │
└───────────────────────┴──────────────────────────────────────────────────┘
```

### Core Storage Principles

1. **Embedded & Zero-Configuration**: Backed by **SQLite 3** via asynchronous `aiosqlite` (`GraphStore`). No external database servers or daemons are required.
2. **Upstream Schema Ownership**: The investigation database schema (`workspaces`, `sessions`, `nodes`, `edges`, `event_log`, `notes`, `node_beliefs`) and finding schemas (`ether.schemas`) are owned by `ether-core`. See [SCHEMA_REGISTRY.md](SCHEMA_REGISTRY.md) for the auto-generated 23-schema reference.
3. **Deterministic Entity Graph**: Findings are normalized and merged into a unified node graph using deterministic **Primary Identity Keys (PIKs)** and SHA-256 node IDs.
4. **Append-Only Event Sourcing**: Tool executions, system lifecycle events, and findings are recorded in `event_log`, supporting timeline queries, replay, and bounded compaction.
5. **Zero-Copy Session Portability**: Sessions can be exported to standalone `.db` archives (with optional credential redaction) and imported across machines using SQLite `ATTACH DATABASE`.

---

## 2. Storage Topology & Runtime Locations

Local paths are centralized in [`cyguide/paths.py`](../../cyguide/paths.py) and [`cyguide/common/preferences.py`](../../cyguide/common/preferences.py):

```text
~/.cyguide/ (or $CYGUIDE_DATA_DIR, mode 0700)
├── cyguide.db               # Default GraphStore SQLite database (mode 0600)
├── settings.json            # Persistent user configuration (PreferencesStore, mode 0600)
├── scratchpad.md            # Operator note-taking scratchpad (PreferencesStore)
├── checkpoints/             # Learning Mode .cyglab archives (mode 0700 dir, 0600 files)
├── exports/                 # Session .db archives and exported notes (mode 0700 dir)
├── reports/                 # Structured Markdown investigation reports (mode 0700 dir)
├── logs/                    # cyguide.log and <action_id>.log execution logs (mode 0700 dir)
└── wordlists/               # User wordlists directory (mode 0700 dir)
```

* **Uniform Runtime Database (`~/.cyguide/cyguide.db`)**: Created automatically on first launch in `$CYGUIDE_DATA_DIR` or `~/.cyguide` (directory `0o700`, database file `0o600`).
* **CLI Overrides ([`cyguide/cli/router.py`](../../cyguide/cli/router.py))**:
  * `cyg --data-dir <path>` overrides the unified data directory.
  * `cyg --db <path>` binds CyGuide to a specific SQLite database path (including `:memory:` for transient runs). When `--db` points outside the default data directory, `PreferencesStore` resolves `settings.json` and `scratchpad.md` alongside that database file (or in-memory for `:memory:`).
* **Connection Lifecycle & Integrity Pragmas (`ether.graph.store.GraphStore`)**:
  * **Writer connection (`_get_conn()`)**: Enforces `PRAGMA foreign_keys = ON`, `PRAGMA trusted_schema = OFF`, `PRAGMA busy_timeout = 5000`; for file-backed databases, also sets `PRAGMA journal_mode = WAL`, `PRAGMA synchronous = NORMAL`, and `PRAGMA cache_size = -16384`.
  * **Reader pool (`get_read_conn()` / `read_snapshot()`)**: Enforces `PRAGMA query_only = ON` and `PRAGMA busy_timeout = 5000` (falling back to the primary connection for `:memory:`).

---

## 3. Upstream Relational Schema (`ether-core`)

`GraphStore.initialize()` executes `SCHEMA_DDL`, creating **seven core relational tables** (plus `idx_nodes_decay`, `FtsIndex` full-text search tables, and optional `vec_findings` virtual table when `sqlite-vec` is available).

### Entity-Relationship Overview

```mermaid
erDiagram
    workspaces ||--o{ sessions : "contains (1:N)"
    sessions ||--o{ nodes : "owns (1:N)"
    sessions ||--o{ edges : "scopes (1:N)"
    sessions ||--o{ event_log : "records (1:N)"
    nodes ||--o{ edges : "source_id"
    nodes ||--o{ edges : "target_id"
    nodes ||--o| node_beliefs : "belief state (1:0..1)"

    workspaces {
        TEXT id PK "UUID string"
        TEXT name "Workspace display name"
        TEXT status "ACTIVE | CLOSED | SYSTEM"
        TIMESTAMP closed_at "Archival timestamp"
        TIMESTAMP created_at "Creation timestamp"
    }

    sessions {
        TEXT id PK "UUID string"
        TEXT workspace_id FK "References workspaces(id) ON DELETE CASCADE"
        TEXT name "Session name"
        TEXT status "ACTIVE | CLOSED | SYSTEM"
        TIMESTAMP closed_at "Archival timestamp"
        TIMESTAMP created_at "Creation timestamp"
    }

    nodes {
        TEXT session_id PK,FK "References sessions(id) ON DELETE CASCADE"
        TEXT id PK "SHA-256(schema_type + sorted_pik)"
        TEXT schema_type "E.g. network.host, network.service"
        TEXT pik_json "Serialized Primary Identity Key JSON"
        TEXT data_json "Serialized merged finding payload JSON"
        TEXT status "confirmed | proposed | stale"
        TEXT action_id "Latest action ID"
        TEXT created_action_id "Originating action ID"
        INTEGER observation_count "Observation counter (default 1)"
        INTEGER ttl_seconds "Decay TTL in seconds (default 3600)"
        TEXT anchor_hash "Invariant cryptographic identity anchor"
        TIMESTAMP last_seen_at "Most recent observation"
        TIMESTAMP created_at "First observation"
        TIMESTAMP updated_at "Last modification"
    }

    edges {
        TEXT session_id PK,FK "References sessions(id) ON DELETE CASCADE"
        TEXT source_id PK,FK "References nodes(session_id, id) ON DELETE CASCADE"
        TEXT target_id PK,FK "References nodes(session_id, id) ON DELETE CASCADE"
        TEXT relation_type PK "parent | resolves_to | whois_data_for | etc."
        TEXT action_id "Originating action ID"
        TIMESTAMP created_at "Creation timestamp"
        TIMESTAMP updated_at "Last modification"
    }

    event_log {
        INTEGER id PK "AUTOINCREMENT sequence"
        TEXT session_id FK "References sessions(id) ON DELETE CASCADE"
        TIMESTAMP timestamp "Execution timestamp"
        TEXT action_payload "ActionRequest JSON"
        TEXT result_payload "Execution metrics/status JSON"
        TEXT human_readable "Formatted UI log line"
        TEXT schema_type "Finding schema type or system.* event"
        TEXT finding_json "Serialized BaseFinding JSON"
        INTEGER closed "0 = Open/Active tab, 1 = Closed tab"
    }

    notes {
        TEXT scope_type PK "session | learning | cyguide.learning.active | workspace"
        TEXT scope_id PK "Session or workspace ID"
        TEXT content "Note text or active session pointer"
        TIMESTAMP updated_at "Last modification"
    }

    node_beliefs {
        TEXT session_id PK,FK "References nodes(session_id, id) ON DELETE CASCADE"
        TEXT node_id PK,FK "References nodes(session_id, id) ON DELETE CASCADE"
        REAL confidence "Belief confidence (default 1.0)"
        INTEGER is_honeypot "0/1 flag"
        INTEGER is_tarpit "0/1 flag"
        TEXT indicators "JSON array of indicator strings"
        TIMESTAMP updated_at "Last modification"
    }
```

### Indexes and timeline retention

Ether manages indexes for session filtering, event time, node identity, decay and edge traversal. Inspect the initialized database in a read-only connection to see the definitions for the installed build.

```sql
SELECT name, tbl_name, sql FROM sqlite_schema
WHERE type = 'index' AND sql IS NOT NULL
ORDER BY tbl_name, name;
```

Ether's `ActionTimelineRepository.compact_timeline` can prune older closed events. A saved session is a useful record of practice, but it cannot guarantee a complete transcript.

## 4. Primary Identity Keys (PIK) & Finding Schemas

All finding schemas live upstream in `ether.schemas` (23 `BaseFinding` models in `ether-core==0.1.5`). Regenerate the [schema registry](SCHEMA_REGISTRY.md) after upgrading Ether. The second command verifies that the committed file matches the installed models.

```bash
.venv/bin/python scripts/generate_schema_registry.py
.venv/bin/python scripts/generate_schema_registry.py --check
```

### Deterministic Node ID Hashing

`GraphStore` calculates deterministic 64-character hex SHA-256 node IDs from `schema_type` and sorted PIK fields (`ether.graph.store._cached_node_id`):

$$\text{Node ID} = \text{SHA-256}\left(\text{schema\_type} + \text{":"} + \text{JSON}_{\text{sorted\_keys}}(\text{PIK})\right)$$

* **Parent & Association Auto-Wiring**: On finding upsert, `GraphStore` ensures parent and association target nodes exist (inserting stub nodes with `INSERT OR IGNORE` if needed) and wires directed edges in `edges`.
* **Batch Ingestion (`upsert_findings_batch`)**: Uses an in-memory `BloomFilter` per session to skip `SELECT ... WHERE id IN (...)` lookups for novel IDs, merges existing `data_json` dictionaries in Python (preserving `null` keys), and performs bulk `INSERT ... ON CONFLICT(session_id, id) DO UPDATE` alongside batched stub, edge, and `event_log` writes through `WriteQueue`.

---

## 5. CyGuide Local Persistence & Learning Checkpoints

### 5.1. `WorkspaceRepository` & `cyguide/coordination/ether/persistence.py`

* **Workspace & Session Validation ([`WorkspaceRepository`](../../cyguide/coordination/workspace_repository.py))**: Enforces case-insensitive workspace/session name uniqueness, blocks custom session creation inside the protected `"Learning Sandbox"` (`status = 'SYSTEM'`), evicts active execution jobs before deletes, and logs `session_closed`/`session_reopened` audit events.
* **Notes Scoping**:
  * Practice/investigation session notes use `notes` with `scope_type = 'session'` and `scope_id = <session_id>`.
  * Learning Mode notes use `scope_type = 'learning'` and `scope_id = <session_id>`.
  * The active Learning Mode attempt pointer is stored in `notes` with `scope_type = 'cyguide.learning.active'` and `scope_id = <workspace_id>`.

### 5.2. Session Export & Import

`GraphStore.export_session()` and `GraphStore.import_session()` use SQLite `ATTACH DATABASE` to copy `workspaces`, `sessions`, `nodes`, `edges`, `event_log`, and `notes` for a single session into or out of a standalone `.db` file. On import, colliding session IDs are replaced cleanly and colliding session names in the target workspace are disambiguated.

### 5.3. Learning Mode `.cyglab` Checkpoints

Learning Mode checkpoints (`.cyglab`) extend `GraphStore.export_session(..., redact_credentials=True)` with CyGuide's `learning_state` table, owned by [`cyguide/coordination/checkpoints.py`](../../cyguide/coordination/checkpoints.py) (with [`cyguide/coordination/migrations.py`](../../cyguide/coordination/migrations.py) retained as a compatibility re-export shim) and consumed by [`cyguide/pedagogy/learning.py`](../../cyguide/pedagogy/learning.py):

```sql
CREATE TABLE IF NOT EXISTS learning_state (
    session_id TEXT PRIMARY KEY,
    primary_target TEXT,
    active_tool TEXT,
    tools_used TEXT,              -- JSON array of tools used in this lab
    tool_configs TEXT,            -- JSON map of per-tool target, flags, recipe_idx
    stdout_log TEXT,              -- JSON array of terminal stdout lines
    explanation_buffer TEXT,      -- AI tutor guidance markdown
    notes TEXT,                   -- Student lab notes
    model_name TEXT,              -- AI model employed
    saved_at TEXT,                -- ISO 8601 UTC timestamp
    nodes_count INTEGER           -- Cached graph node count (NULL on metadata-only saves)
);
```

#### Checkpoint Invariants & Migrations

1. **Atomic Creation (`0o600`)**: Checkpoints are staged in a `TemporaryDirectory` inside the destination directory with `0o600` permissions and moved into place via `os.replace()`.
2. **Hardened Connections**: Both save and load paths execute `PRAGMA trusted_schema = OFF` and `PRAGMA foreign_keys = ON`.
3. **Forward-Only Schema Migrations (`migrate_checkpoint_schema`)**: Inspects `PRAGMA user_version` (migrating to `user_version = 2` for `primary_target`, `active_tool`, `tools_used`, `tool_configs`) and independently checks `PRAGMA table_info(learning_state)` for `nodes_count` so Ether-exported databases with their own `user_version` still receive the column cleanly.

---

## 6. Common Query Patterns

### 6.1. Hierarchical Host-to-Service Graph
```sql
SELECT
    h.pik_json AS host_pik,
    h.data_json AS host_data,
    s.pik_json AS service_pik,
    s.data_json AS service_data
FROM nodes h
JOIN edges e ON e.source_id = h.id AND e.session_id = h.session_id
JOIN nodes s ON e.target_id = s.id AND e.session_id = s.session_id
WHERE h.session_id = :session_id
  AND h.schema_type = 'network.host'
  AND s.schema_type = 'network.service'
  AND e.relation_type = 'has_service'
  AND h.status = 'confirmed'
  AND s.status = 'confirmed';
```

### 6.2. Workspace-Wide Finding Counts
```sql
SELECT
    n.schema_type,
    COUNT(*) AS total_count
FROM nodes n
JOIN sessions s ON n.session_id = s.id
WHERE s.workspace_id = :workspace_id
  AND n.status = 'confirmed'
GROUP BY n.schema_type
ORDER BY total_count DESC;
```

### 6.3. Open Workbench Event Log Entries
```sql
SELECT
    id,
    timestamp,
    action_payload,
    result_payload,
    human_readable
FROM event_log
WHERE session_id = :session_id
  AND (closed IS NULL OR closed = 0)
ORDER BY timestamp ASC, id ASC;
```

---

## 7. Data Governance & Maintenance

1. **Upstream Changes**: Alterations to `GraphStore` tables, indexes, or `ether.schemas` must be made in `ether-core`, followed by regenerating [SCHEMA_REGISTRY.md](SCHEMA_REGISTRY.md) with `python3 scripts/generate_schema_registry.py`.
2. **Testing with clean state** — Use a fresh directory with `cyg --data-dir PATH`. Stop CyGuide and back up the existing directory before migration. Keep the original database, SQLite sidecars and personal checkpoints together.
