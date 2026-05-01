"""
In-memory persistence was removed in favor of Supabase-backed repositories.

This module is intentionally kept as a lightweight marker during migration so
legacy imports fail loudly if reintroduced.
"""


class InMemoryStoreRemoved(RuntimeError):
    pass
