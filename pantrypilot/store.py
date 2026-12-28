"""Thread-safe SQLite repository for PantryPilot's synthetic pantry and orders."""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Literal

from pantrypilot.config import get_settings
from pantrypilot.data.seed_data import build_default_pantry
from pantrypilot.models import GroceryLineItem, GroceryOrder, PantryItem

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS pantry_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL,
    quantity REAL NOT NULL CHECK (quantity >= 0),
    unit TEXT NOT NULL,
    expires_on TEXT NOT NULL,
    allergens_json TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS grocery_orders (
    order_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL,
    total_usd REAL NOT NULL CHECK (total_usd >= 0),
    items_json TEXT NOT NULL,
    requires_confirmation INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
"""


class PantryStore:
    """SQLite-backed store using strictly parameterized queries."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            conn = sqlite3.connect(self.db_path, timeout=15.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def seed_if_empty(self, today: date | None = None) -> int:
        """Populate synthetic pantry data only when the table is empty."""
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM pantry_items").fetchone()
            if row is not None and int(row["cnt"]) > 0:
                return 0
        return self.reset_and_seed(today=today)

    def reset_and_seed(self, today: date | None = None) -> int:
        """Clear pantry items and insert a fresh synthetic inventory."""
        now = datetime.now(UTC).isoformat()
        items = build_default_pantry(today=today)
        with self._connect() as conn:
            conn.execute("DELETE FROM pantry_items")
            conn.executemany(
                """
                INSERT INTO pantry_items (name, category, quantity, unit, expires_on, allergens_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        item.name,
                        item.category,
                        item.quantity,
                        item.unit,
                        item.expires_on.isoformat(),
                        json.dumps(item.allergens),
                        now,
                    )
                    for item in items
                ],
            )
        return len(items)

    @staticmethod
    def _row_to_item(row: sqlite3.Row) -> PantryItem:
        return PantryItem(
            id=int(row["id"]),
            name=str(row["name"]),
            category=row["category"],
            quantity=float(row["quantity"]),
            unit=str(row["unit"]),
            expires_on=date.fromisoformat(str(row["expires_on"])),
            allergens=json.loads(str(row["allergens_json"])),
            updated_at=datetime.fromisoformat(str(row["updated_at"])),
        )

    def list_items(
        self, category: str | None = None, include_empty: bool = False
    ) -> list[PantryItem]:
        """Return pantry items ordered by nearest expiry date."""
        clauses: list[str] = []
        params: list[object] = []
        if not include_empty:
            clauses.append("quantity > 0")
        if category:
            clauses.append("category = ?")
            params.append(category.strip().lower())
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        query = f"SELECT * FROM pantry_items {where} ORDER BY expires_on ASC, name ASC"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_item(r) for r in rows]

    def get_item(self, name: str) -> PantryItem | None:
        """Look up a single pantry item by normalized name."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM pantry_items WHERE name = ?",
                (name.strip().lower(),),
            ).fetchone()
        return self._row_to_item(row) if row is not None else None

    def get_expiring_items(
        self, within_days: int = 3, today: date | None = None
    ) -> list[PantryItem]:
        """Return non-empty items expiring on or before `today + within_days`."""
        cutoff = (today or date.today()) + timedelta(days=within_days)
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM pantry_items
                WHERE quantity > 0 AND expires_on <= ?
                ORDER BY expires_on ASC, name ASC
                """,
                (cutoff.isoformat(),),
            ).fetchall()
        return [self._row_to_item(r) for r in rows]

    def upsert_item(self, item: PantryItem) -> PantryItem:
        """Insert a new pantry item or replace its quantity/expiry if it exists."""
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO pantry_items (name, category, quantity, unit, expires_on, allergens_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    category = excluded.category,
                    quantity = excluded.quantity,
                    unit = excluded.unit,
                    expires_on = excluded.expires_on,
                    allergens_json = excluded.allergens_json,
                    updated_at = excluded.updated_at
                """,
                (
                    item.name,
                    item.category,
                    item.quantity,
                    item.unit,
                    item.expires_on.isoformat(),
                    json.dumps(item.allergens),
                    now,
                ),
            )
            row = conn.execute(
                "SELECT * FROM pantry_items WHERE name = ?",
                (item.name,),
            ).fetchone()
        assert row is not None
        return self._row_to_item(row)

    def consume_item(self, name: str, amount: float) -> PantryItem | None:
        """Deduct `amount` from an item (flooring at 0). Returns None if missing."""
        if amount <= 0:
            msg = "amount must be strictly positive"
            raise ValueError(msg)
        normalized = name.strip().lower()
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM pantry_items WHERE name = ?",
                (normalized,),
            ).fetchone()
            if row is None:
                return None
            remaining = max(0.0, round(float(row["quantity"]) - amount, 4))
            conn.execute(
                "UPDATE pantry_items SET quantity = ?, updated_at = ? WHERE name = ?",
                (remaining, now, normalized),
            )
            updated = conn.execute(
                "SELECT * FROM pantry_items WHERE name = ?",
                (normalized,),
            ).fetchone()
        return self._row_to_item(updated) if updated is not None else None

    def delete_item(self, name: str) -> bool:
        """Remove a pantry item by name. Returns True if a row was deleted."""
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM pantry_items WHERE name = ?",
                (name.strip().lower(),),
            )
        return cursor.rowcount > 0

    def create_order(
        self,
        *,
        user_id: str,
        items: list[GroceryLineItem],
        total_usd: float,
        status: Literal["confirmed", "cancelled", "pending_confirmation"],
        requires_confirmation: bool,
    ) -> GroceryOrder:
        """Persist a synthetic grocery order record."""
        order_id = f"ord_{uuid.uuid4().hex[:10]}"
        now = datetime.now(UTC)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO grocery_orders (order_id, user_id, status, total_usd, items_json, requires_confirmation, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    user_id,
                    status,
                    round(total_usd, 2),
                    json.dumps([item.model_dump(mode="json") for item in items]),
                    int(requires_confirmation),
                    now.isoformat(),
                ),
            )
        return GroceryOrder(
            order_id=order_id,
            user_id=user_id,
            status=status,
            total_usd=round(total_usd, 2),
            items=items,
            requires_confirmation=requires_confirmation,
            created_at=now,
        )

    def list_orders(self, user_id: str | None = None) -> list[GroceryOrder]:
        """List stored synthetic grocery orders newest first."""
        with self._connect() as conn:
            if user_id:
                rows = conn.execute(
                    "SELECT * FROM grocery_orders WHERE user_id = ? ORDER BY created_at DESC",
                    (user_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM grocery_orders ORDER BY created_at DESC"
                ).fetchall()
        return [
            GroceryOrder(
                order_id=str(row["order_id"]),
                user_id=str(row["user_id"]),
                status=row["status"],
                total_usd=float(row["total_usd"]),
                items=[
                    GroceryLineItem.model_validate(i) for i in json.loads(str(row["items_json"]))
                ],
                requires_confirmation=bool(row["requires_confirmation"]),
                created_at=datetime.fromisoformat(str(row["created_at"])),
            )
            for row in rows
        ]

    def ping(self) -> bool:
        """Return True if SQLite responds to a lightweight health query."""
        with self._connect() as conn:
            row = conn.execute("SELECT 1 AS ok").fetchone()
        return row is not None and int(row["ok"]) == 1


_store_lock = threading.Lock()
_default_store: PantryStore | None = None


def get_store() -> PantryStore:
    """Return the process-wide PantryStore, seeding synthetic items on first use."""
    global _default_store
    with _store_lock:
        settings = get_settings()
        if _default_store is None or _default_store.db_path != settings.db_path:
            _default_store = PantryStore(settings.db_path)
            _default_store.seed_if_empty()
        return _default_store


def reset_store_singleton() -> None:
    """Clear the cached store singleton (used in tests)."""
    global _default_store
    with _store_lock:
        _default_store = None
