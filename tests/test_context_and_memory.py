"""Tests for persistent SqliteSessionService, `user:` state isolation, and MemoryService."""

from __future__ import annotations

from google.adk.events import Event, EventActions
from google.adk.memory import InMemoryMemoryService
from google.adk.sessions.sqlite_session_service import SqliteSessionService
from google.genai import types

from pantrypilot.config import Settings


async def test_sqlite_session_persists_user_state_across_sessions_and_restarts(
    isolated_env: Settings,
) -> None:
    db_file = str(isolated_env.session_db_url.removeprefix("sqlite:///"))
    svc1 = SqliteSessionService(db_path=db_file)

    s1 = await svc1.create_session(app_name="pantrypilot", user_id="alice")
    event = Event(
        invocation_id="inv-1",
        author="preference_coach",
        content=types.Content(
            role="model",
            parts=[types.Part.from_text(text="Saved peanut allergy and $50 budget for Alice.")],
        ),
        actions=EventActions(
            state_delta={"user:allergies": ["peanut"], "user:weekly_budget_usd": 50.0}
        ),
    )
    await svc1.append_event(s1, event)

    # Simulate process restart with a brand-new SqliteSessionService instance.
    svc2 = SqliteSessionService(db_path=db_file)
    s2 = await svc2.create_session(app_name="pantrypilot", user_id="alice")
    assert s2.state["user:allergies"] == ["peanut"]
    assert s2.state["user:weekly_budget_usd"] == 50.0

    # Other users remain completely isolated.
    bob = await svc2.create_session(app_name="pantrypilot", user_id="bob")
    assert "user:allergies" not in bob.state


async def test_memory_service_recalls_prior_session(isolated_env: Settings) -> None:
    db_file = str(isolated_env.session_db_url.removeprefix("sqlite:///"))
    session_svc = SqliteSessionService(db_path=db_file)
    memory_svc = InMemoryMemoryService()

    s1 = await session_svc.create_session(app_name="pantrypilot", user_id="alice")
    await session_svc.append_event(
        s1,
        Event(
            invocation_id="inv-mem",
            author="user",
            content=types.Content(
                role="user",
                parts=[
                    types.Part.from_text(text="I love spicy red lentil curry on rainy Fridays.")
                ],
            ),
        ),
    )
    await memory_svc.add_session_to_memory(s1)

    hits = await memory_svc.search_memory(
        app_name="pantrypilot",
        user_id="alice",
        query="lentil curry",
    )
    assert len(hits.memories) >= 1
