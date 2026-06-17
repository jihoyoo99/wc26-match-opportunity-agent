"""Persistence.

SQLite store. Tables: preferences, snapshots, digests, alerts_sent. Single
source of truth for preferences and history across runs.
"""

from app.store.history import HistoryStore
from app.store.preferences import PreferenceStore

__all__ = ["HistoryStore", "PreferenceStore"]
