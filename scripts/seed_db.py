"""Seed or inspect PantryPilot's synthetic SQLite pantry database."""

from __future__ import annotations

import argparse

from pantrypilot.config import get_settings
from pantrypilot.store import PantryStore


def main() -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description="Manage PantryPilot's synthetic SQLite DB.")
    parser.add_argument("--reset", action="store_true", help="Drop existing items and re-seed.")
    args = parser.parse_args()

    settings = get_settings()
    store = PantryStore(settings.db_path)
    if args.reset:
        count = store.reset_and_seed()
        print(f"Reset and seeded {count} synthetic pantry items into {settings.db_path}.")
    else:
        count = store.seed_if_empty()
        if count:
            print(f"Seeded {count} synthetic pantry items into {settings.db_path}.")
        else:
            print(
                f"Database already populated ({len(store.list_items())} items) at {settings.db_path}."
            )

    print("\nExpiring within 3 days:")
    for item in store.get_expiring_items(within_days=3):
        print(f"  - {item.name}: {item.quantity} {item.unit} (expires {item.expires_on})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
