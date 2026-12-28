"""Tests for the synthetic SQLite PantryStore and seed data."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest

from pantrypilot.models import GroceryLineItem, PantryItem
from pantrypilot.store import PantryStore


def test_seed_is_idempotent(tmp_path: Path) -> None:
    store = PantryStore(tmp_path / "test.db")
    anchor = date(2026, 6, 1)
    first = store.seed_if_empty(today=anchor)
    second = store.seed_if_empty(today=anchor)
    assert first > 10
    assert second == 0
    assert store.ping() is True


def test_crud_and_expiry_queries(tmp_path: Path) -> None:
    store = PantryStore(tmp_path / "test.db")
    anchor = date(2026, 6, 1)
    store.reset_and_seed(today=anchor)

    expiring = store.get_expiring_items(within_days=2, today=anchor)
    names = {i.name for i in expiring}
    assert {"baby spinach", "greek yogurt", "chicken breast"} <= names
    assert "rolled oats" not in names

    added = store.upsert_item(
        PantryItem(
            name="  Carrots ",
            category="produce",
            quantity=500,
            unit="g",
            expires_on=anchor + timedelta(days=10),
        )
    )
    assert added.name == "carrots"
    assert store.get_item("carrots") is not None

    consumed = store.consume_item("carrots", 200)
    assert consumed is not None and consumed.quantity == 300

    floored = store.consume_item("carrots", 999)
    assert floored is not None and floored.quantity == 0
    assert store.list_items(category="produce", include_empty=False)
    assert all(i.name != "carrots" for i in store.list_items(include_empty=False))
    assert any(i.name == "carrots" for i in store.list_items(include_empty=True))

    assert store.delete_item("carrots") is True
    assert store.delete_item("carrots") is False

    with pytest.raises(ValueError, match="strictly positive"):
        store.consume_item("rolled oats", -5)


def test_orders_persistence(tmp_path: Path) -> None:
    store = PantryStore(tmp_path / "test.db")
    line = GroceryLineItem(
        name="blueberries",
        missing_quantity=150,
        unit="g",
        packs_to_buy=1,
        pack_size=200,
        unit_pack_price_usd=3.80,
        estimated_cost_usd=3.80,
        category="produce",
    )
    order = store.create_order(
        user_id="u1",
        items=[line],
        total_usd=3.80,
        status="confirmed",
        requires_confirmation=False,
    )
    assert order.order_id.startswith("ord_")
    loaded = store.list_orders(user_id="u1")
    assert len(loaded) == 1
    assert loaded[0].order_id == order.order_id
    assert store.list_orders(user_id="other") == []


def test_parameterized_sql_blocks_injection(tmp_path: Path) -> None:
    store = PantryStore(tmp_path / "test.db")
    store.seed_if_empty()
    assert store.get_item("'; DROP TABLE pantry_items; --") is None
    assert len(store.list_items()) > 0
