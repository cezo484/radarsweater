import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
from agent import (Program, Store, build_brief, score_program, PineconeConnector,
                   LLMConnector, chat_answer, GEMINI_MODELS)  # noqa: E402


def test_scoring_orders_fresh_high_reward_first(tmp_path=None):
    today = datetime(2026, 12, 26, tzinfo=timezone.utc)
    fresh = Program(name="Fresh", reward_usd=5000, discovered="2026-12-26", status="researching")
    stale = Program(name="Stale", reward_usd=5000, discovered="2026-11-01", status="watching")
    assert score_program(fresh, today) > score_program(stale, today)


def test_deadline_pressure_and_expiry():
    today = datetime(2026, 12, 26, tzinfo=timezone.utc)
    urgent = Program(name="Urgent", reward_usd=100, deadline="2026-12-28")
    expired = Program(name="Expired", reward_usd=100, deadline="2026-12-20")
    assert score_program(urgent, today) > score_program(expired, today)


def test_brief_totals_and_waiting(tmp_path=None):
    import tempfile
    store = Store(Path(tempfile.mkdtemp()) / "store.json")
    store.upsert(Program(name="A", reward_usd=1000, status="waiting"))
    store.upsert(Program(name="B", reward_usd=500, status="closed"))
    store.add_reminder("check replies", "2026-12-26")
    brief = build_brief(store, datetime(2026, 12, 26, tzinfo=timezone.utc))
    assert brief["totals"]["open"] == 1
    assert brief["totals"]["nominal_reward_usd"] == 1000
    assert brief["waiting_replies"] == ["A"]
    assert len(brief["due_reminders"]) == 1


def test_connector_honest_fallback():
    conn = PineconeConnector(list_url="http://127.0.0.1:9/nope", timeout=0.5)
    status = conn.discover()
    assert status["state"] == "unavailable"
    assert status["key_on_sprite"] is False
    assert conn.remember_brief({"date": "2026-12-26", "top": [],
                                "totals": {"open": 0}})["stored"] == "local-only"


def test_chat_local_retrieval_answers_from_data():
    import tempfile
    store = Store(Path(tempfile.mkdtemp()) / "store.json")
    store.upsert(Program(name="Alpha Program", reward_usd=10000, status="researching",
                         deadline="2026-12-28"))
    store.upsert(Program(name="Beta Report", reward_usd=500, status="waiting"))
    llm = LLMConnector(list_url="http://127.0.0.1:9/nope", timeout=0.5)
    today = datetime(2026, 12, 26, tzinfo=timezone.utc)
    top = chat_answer(store, None, llm, "What is my top priority?", today)
    assert top["mode"] == "local retrieval" and "Alpha Program" in top["answer"]
    due = chat_answer(store, None, llm, "Any deadlines soon?", today)
    assert "Alpha Program" in due["answer"]
    waiting = chat_answer(store, None, llm, "Who is waiting for a reply?", today)
    assert "Beta Report" in waiting["answer"]
    assert llm.discover()["state"] == "unavailable"


def test_chat_uses_llm_when_connector_answers():
    import tempfile
    store = Store(Path(tempfile.mkdtemp()) / "store.json")
    store.upsert(Program(name="Alpha Program", reward_usd=10000, status="researching"))

    class StubLLM(LLMConnector):
        def complete(self, system, message):
            assert "Alpha Program" in system  # grounded in live data
            self.provider, self.model = "gemini", GEMINI_MODELS[0]
            return "Work on Alpha Program first."

    out = chat_answer(store, None, StubLLM(), "What first?",
                      datetime(2026, 12, 26, tzinfo=timezone.utc))
    assert out["mode"] == "llm:gemini"
    assert "Alpha Program" in out["answer"]
    # Retired model must never be first choice again (live 404, 2026-12-26).
    assert "gemini-2.0-flash" not in GEMINI_MODELS


if __name__ == "__main__":
    test_scoring_orders_fresh_high_reward_first()
    test_deadline_pressure_and_expiry()
    test_brief_totals_and_waiting()
    test_connector_honest_fallback()
    test_chat_local_retrieval_answers_from_data()
    test_chat_uses_llm_when_connector_answers()
    print("6/6 tests PASS")
