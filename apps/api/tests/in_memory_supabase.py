"""Deterministic in-memory Supabase PostgREST simulator for offline CI/pytest.

Only activated by tests/conftest.py when SUPABASE_URL points to the offline
mock fixture (https://mock-project.supabase.co). Production code never uses
this module and always talks directly to real Supabase/PostgreSQL.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


@dataclass
class FakeResponse:
    data: list[dict[str, Any]] | None
    count: int | None = None
    error: Any = None


class FakeDBError(RuntimeError):
    """Raised to simulate a Postgres/PostgREST failure."""


_UNIQUE_CONSTRAINTS: dict[str, list[tuple[str, ...]]] = {
    "users": [("id",), ("email",)],
    "creator_profiles": [("user_id",)],
    "workspace_state": [("user_id",)],
    "content_sources": [("user_id", "content_hash")],
    "uploaded_scripts": [("user_id", "content_hash")],
    "creator_patterns": [("user_id", "pattern_key")],
    "social_accounts": [("user_id", "platform")],
    "social_content": [("social_account_id", "platform_content_id")],
    "creator_platform_connections": [("user_id", "platform")],
    "creator_niche_profiles": [("user_id", "niche")],
}


class FakeTableQuery:
    def __init__(self, db: "InMemorySupabaseClient", table_name: str) -> None:
        self._db = db
        self._table_name = table_name
        self._op: str | None = None
        self._payload: Any = None
        self._on_conflict: tuple[str, ...] = ("id",)
        self._ignore_duplicates = False
        self._filters: list[tuple[str, str, Any]] = []
        self._order_col: str | None = None
        self._order_desc: bool = False
        self._limit: int | None = None
        self._range_start: int | None = None
        self._range_end: int | None = None
        self._count_mode: str | None = None

    def select(self, _columns: str = "*", count: str | None = None) -> "FakeTableQuery":
        self._op = "select"
        self._count_mode = count
        return self

    def insert(self, payload: dict[str, Any] | list[dict[str, Any]]) -> "FakeTableQuery":
        self._op = "insert"
        self._payload = payload
        return self

    def upsert(
        self,
        payload: dict[str, Any] | list[dict[str, Any]],
        on_conflict: str = "id",
        ignore_duplicates: bool = False,
    ) -> "FakeTableQuery":
        self._op = "upsert"
        self._payload = payload
        self._on_conflict = tuple(c.strip() for c in on_conflict.split(",") if c.strip())
        self._ignore_duplicates = ignore_duplicates
        return self

    def update(self, payload: dict[str, Any]) -> "FakeTableQuery":
        self._op = "update"
        self._payload = payload
        return self

    def delete(self) -> "FakeTableQuery":
        self._op = "delete"
        return self

    def eq(self, col: str, val: Any) -> "FakeTableQuery":
        self._filters.append(("eq", col, val))
        return self

    def neq(self, col: str, val: Any) -> "FakeTableQuery":
        self._filters.append(("neq", col, val))
        return self

    def in_(self, col: str, vals: list[Any]) -> "FakeTableQuery":
        self._filters.append(("in", col, list(vals)))
        return self

    def order(self, col: str, desc: bool = False) -> "FakeTableQuery":
        self._order_col = col
        self._order_desc = desc
        return self

    def limit(self, count: int) -> "FakeTableQuery":
        self._limit = count
        return self

    def range(self, start: int, end: int) -> "FakeTableQuery":
        self._range_start = start
        self._range_end = end
        return self

    def _matches(self, row: dict[str, Any]) -> bool:
        for op, col, val in self._filters:
            row_val = row.get(col)
            if op == "eq":
                if str(row_val) != str(val) if (row_val is not None and val is not None and not isinstance(val, bool)) else row_val != val:
                    return False
            elif op == "neq":
                if row_val == val:
                    return False
            elif op == "in":
                if row_val not in val and str(row_val) not in [str(v) for v in val]:
                    return False
        return True

    @staticmethod
    def _with_defaults(row: dict[str, Any]) -> dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat()
        out = deepcopy(row)
        out.setdefault("id", str(uuid4()))
        out.setdefault("created_at", now_iso)
        out.setdefault("updated_at", now_iso)
        return out

    def _check_unique(self, candidate: dict[str, Any], rows: list[dict[str, Any]], skip_idx: int | None = None) -> None:
        for cols in _UNIQUE_CONSTRAINTS.get(self._table_name, []):
            if any(candidate.get(c) is None for c in cols):
                continue
            for idx, existing in enumerate(rows):
                if skip_idx is not None and idx == skip_idx:
                    continue
                if all(existing.get(c) == candidate.get(c) for c in cols):
                    raise FakeDBError(
                        f"duplicate key value violates unique constraint on {self._table_name} ({', '.join(cols)})"
                    )

    def execute(self) -> FakeResponse:
        self._db.check_failure(self._table_name, self._op)
        rows = self._db._tables.setdefault(self._table_name, [])

        if self._op == "select":
            matched = [deepcopy(r) for r in rows if self._matches(r)]
            total_count = len(matched)
            if self._order_col:
                matched.sort(
                    key=lambda r: (r.get(self._order_col) is None, str(r.get(self._order_col) or "")),
                    reverse=self._order_desc,
                )
            if self._range_start is not None and self._range_end is not None:
                matched = matched[self._range_start : self._range_end + 1]
            if self._limit is not None:
                matched = matched[: self._limit]
            return FakeResponse(
                data=matched,
                count=total_count if self._count_mode == "exact" else None,
            )

        if self._op == "insert":
            items = self._payload if isinstance(self._payload, list) else [self._payload]
            inserted: list[dict[str, Any]] = []
            for raw in items:
                candidate = self._with_defaults(raw)
                self._check_unique(candidate, rows)
                rows.append(candidate)
                inserted.append(deepcopy(candidate))
            return FakeResponse(data=inserted)

        if self._op == "upsert":
            items = self._payload if isinstance(self._payload, list) else [self._payload]
            result: list[dict[str, Any]] = []
            for raw in items:
                conflict_idx = None
                for idx, existing in enumerate(rows):
                    if all(
                        raw.get(c) is not None and str(existing.get(c)) == str(raw.get(c))
                        for c in self._on_conflict
                    ):
                        conflict_idx = idx
                        break

                if conflict_idx is not None:
                    if self._ignore_duplicates:
                        result.append(deepcopy(rows[conflict_idx]))
                        continue
                    merged = deepcopy(rows[conflict_idx])
                    merged.update(deepcopy(raw))
                    merged["updated_at"] = datetime.now(timezone.utc).isoformat()
                    self._check_unique(merged, rows, skip_idx=conflict_idx)
                    rows[conflict_idx] = merged
                    result.append(deepcopy(merged))
                else:
                    candidate = self._with_defaults(raw)
                    self._check_unique(candidate, rows)
                    rows.append(candidate)
                    result.append(deepcopy(candidate))
            return FakeResponse(data=result)

        if self._op == "update":
            updated: list[dict[str, Any]] = []
            now_iso = datetime.now(timezone.utc).isoformat()
            for idx, row in enumerate(rows):
                if self._matches(row):
                    candidate = deepcopy(row)
                    candidate.update(deepcopy(self._payload))
                    candidate["updated_at"] = now_iso
                    self._check_unique(candidate, rows, skip_idx=idx)
                    rows[idx] = candidate
                    updated.append(deepcopy(candidate))
            return FakeResponse(data=updated)

        if self._op == "delete":
            deleted: list[dict[str, Any]] = []
            kept: list[dict[str, Any]] = []
            for row in rows:
                if self._matches(row):
                    deleted.append(deepcopy(row))
                else:
                    kept.append(row)
            self._db._tables[self._table_name] = kept
            return FakeResponse(data=deleted)

        return FakeResponse(data=[])


class InMemorySupabaseClient:
    """Shared in-memory Supabase client singleton for offline test execution."""

    _tables: dict[str, list[dict[str, Any]]] = {}
    _fail_tables: dict[str, str | None] = {}

    @classmethod
    def reset(cls) -> None:
        cls._tables.clear()
        cls._fail_tables.clear()

    @classmethod
    def fail_on(cls, table_name: str, op: str | None = None) -> None:
        cls._fail_tables[table_name] = op

    @classmethod
    def clear_failure(cls, table_name: str | None = None) -> None:
        if table_name is None:
            cls._fail_tables.clear()
        else:
            cls._fail_tables.pop(table_name, None)

    def check_failure(self, table_name: str, op: str | None) -> None:
        if table_name in self._fail_tables:
            target_op = self._fail_tables[table_name]
            if target_op is None or target_op == op:
                raise FakeDBError(f"Simulated database failure on {table_name} ({op})")

    def table(self, name: str) -> FakeTableQuery:
        return FakeTableQuery(self, name)
