import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
from agent import (Trip, Store, plan_trip, budget_breakdown, build_overview,
                   PineconeConnector, LLMConnector, chat_answer,
                   GEMINI_MODELS)  # noqa: E402


def test_plan_day_cards_and_budget():
    plan = plan_trip(Trip(city="Istanbul", days=3, budget_usd=900,
                          interests=["food", "history"]))
    assert len(plan["days_plan"]) == 3
    assert plan["per_day_usd"] == 300.0
    assert abs(sum(b["amount_usd"] for b in plan["budget"]) - 900) < 0.01
    assert "Hagia Sophia" in str(plan["days_plan"]) or "Sultanahmet" in str(plan["days_plan"])
    assert any("sweater" in item for item in plan["packing"])


def test_unknown_city_generic_plan():
    plan = plan_trip(Trip(city="Nowhereville", days=2, budget_usd=400))
    assert len(plan["days_plan"]) == 2
    assert plan["country"] == ""


def test_trip_clamps_and_interests():
    trip = Trip(city="Paris", days=99, budget_usd=-5, interests=["food", "bogus"])
    assert trip.days == 30 and trip.budget_usd == 0.0
    assert trip.interests == ["food"]
    assert trip.id == "paris-30d"


def test_store_overview_and_delete():
    store = Store(Path(tempfile.mkdtemp()) / "store.json")
    store.upsert(Trip(city="Kyoto", days=4, budget_usd=1200, status="planned"))
    store.upsert(Trip(city="Rome", days=2, budget_usd=500, status="done"))
    overview = build_overview(store)
    assert overview["totals"]["planned"] == 1
    assert overview["totals"]["days"] == 4
    assert overview["totals"]["budget_usd"] == 1200
    assert store.delete("kyoto-4d") is True
    assert store.delete("kyoto-4d") is False


def test_connector_honest_fallback():
    conn = PineconeConnector(list_url="http://127.0.0.1:9/nope", timeout=0.5)
    status = conn.discover()
    assert status["state"] == "unavailable"
    assert status["key_on_sprite"] is False
    assert conn.remember_trip(Trip(city="Paris"))["stored"] == "local-only"


def test_chat_local_retrieval_travel():
    store = Store(Path(tempfile.mkdtemp()) / "store.json")
    store.upsert(Trip(city="Kyoto", days=4, budget_usd=1200))
    llm = LLMConnector(list_url="http://127.0.0.1:9/nope", timeout=0.5)
    today = datetime(2026, 12, 26, tzinfo=timezone.utc)
    plan = chat_answer(store, None, llm, "Plan 3 days in Paris, budget $900", today)
    assert plan["mode"] == "local retrieval"
    assert "Paris" in plan["answer"] and "$900" in plan["answer"]
    saved = chat_answer(store, None, llm, "Show my saved trips", today)
    assert "Kyoto" in saved["answer"]
    assert llm.discover()["state"] == "unavailable"


def test_chat_uses_llm_when_connector_answers():
    store = Store(Path(tempfile.mkdtemp()) / "store.json")
    store.upsert(Trip(city="Kyoto", days=4, budget_usd=1200))

    class StubLLM(LLMConnector):
        def complete(self, system, message):
            assert "Kyoto" in system  # grounded in saved trips
            self.provider, self.model = "gemini", GEMINI_MODELS[0]
            return "In Kyoto, start with Fushimi Inari at dawn."

    out = chat_answer(store, None, StubLLM(), "Kyoto tips?",
                      datetime(2026, 12, 26, tzinfo=timezone.utc))
    assert out["mode"] == "llm:gemini"
    assert "Kyoto" in out["answer"]
    # Retired model must never be first choice again (live 404, 2026-12-26).
    assert "gemini-2.0-flash" not in GEMINI_MODELS


if __name__ == "__main__":
    test_plan_day_cards_and_budget()
    test_unknown_city_generic_plan()
    test_trip_clamps_and_interests()
    test_store_overview_and_delete()
    test_connector_honest_fallback()
    test_chat_local_retrieval_travel()
    test_chat_uses_llm_when_connector_answers()
    print("7/7 tests PASS")


def test_end_date_derives_days_and_clamps():
    t = Trip(city="Lisbon", days=3, start_date="2027-03-10", end_date="2027-03-14")
    assert t.days == 5
    bad = Trip(city="Lisbon", start_date="2027-03-14", end_date="2027-03-10")
    assert bad.days == 1 and bad.end_date == "2027-03-14"
