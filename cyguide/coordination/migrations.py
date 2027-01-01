"""Compatibility re-export for checkpoint schema migrations.

Consolidated into :mod:`cyguide.coordination.checkpoints`.
"""

from cyguide.coordination.checkpoints import migrate_checkpoint_schema

__all__ = ["migrate_checkpoint_schema"]
