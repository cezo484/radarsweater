"""RadarSweater: a personal bug-bounty radar agent for a Fly.io Sprite.

Zero third-party dependencies (Python standard library only), so it runs
anywhere Python 3.11+ runs, including a fresh Sprite, with no install step.

What it does
------------
- Keeps a personal watchlist of bug bounty programs (name, reward, deadline,
  channel, status) in a local JSON store on the Sprite's persistent disk.
- Scores and ranks programs by reward, freshness and deadline pressure.
- Builds a daily brief: top opportunities, deadlines inside 72 hours,
  reports waiting for a reply, and a reminder list.
- Remembers briefs semantically through the Pinecone Sprites connector
  (partner prize) when the gateway exposes it; the API key never enters
  the Sprite. Without the connector it falls back to local storage and
  says so honestly in the UI.
- Serves a deliberately gloriously tacky "ugly sweater" web UI plus a
  JSON API, so the demo is one URL.
"""
from __future__ import annotations

import json
import math
import os
import re
import time
import urllib.request
import urllib.error
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone, timedelta
from pathlib import Path

GATEWAY_LIST_URL = "http://sprite.internal/v1/gateway/list?provider=pinecone"
DATA_DIR = Path(os.environ.get("RADARSWEATER_DATA", Path(__file__).resolve().parent.parent / "data"))
STORE_PATH = DATA_DIR / "store.json"


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Program:
    name: str
    reward_usd: float = 0.0
    deadline: str = ""          # ISO date or empty
    channel: str = ""
    status: str = "watching"    # watching | researching | submitted | waiting | closed
    discovered: str = ""        # ISO date
    notes: str = ""
    id: str = field(default="")

    def __post_init__(self):
        if not self.id:
            self.id = re.sub(r"[^a-z0-9]+", "-", self.name.lower()).strip("-") or "program"
        if not self.discovered:
            self.discovered = _now().date().isoformat()


def score_program(p: Program, today: datetime | None = None) -> float:
    """Rank: log-scaled reward + freshness + deadline pressure + status."""
    today = today or _now()
    score = math.log10(max(p.reward_usd, 1.0)) * 20.0
    try:
        age_days = (today.date() - datetime.fromisoformat(p.discovered).date()).days
    except ValueError:
        age_days = 30
    score += max(0.0, 20.0 - age_days)          # fresh programs first
    if p.deadline:
        try:
            days_left = (datetime.fromisoformat(p.deadline).date() - today.date()).days
            if days_left < 0:
                score -= 50.0                    # expired
            elif days_left <= 3:
                score += 25.0                    # urgent
            elif days_left <= 14:
                score += 10.0
        except ValueError:
            pass
    score += {"researching": 8.0, "watching": 4.0, "submitted": 2.0,
              "waiting": 1.0, "closed": -100.0}.get(p.status, 0.0)
    return round(score, 2)


class Store:
    def __init__(self, path: Path = STORE_PATH):
        self.path = path
        self.programs: list[Program] = []
        self.reminders: list[dict] = []
        self.briefs: list[dict] = []
        self.load()

    def load(self):
        if self.path.exists():
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            self.programs = [Program(**p) for p in raw.get("programs", [])]
            self.reminders = raw.get("reminders", [])
            self.briefs = raw.get("briefs", [])

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({
            "programs": [asdict(p) for p in self.programs],
            "reminders": self.reminders,
            "briefs": self.briefs[-60:],
        }, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path)

    def upsert(self, program: Program) -> Program:
        for i, existing in enumerate(self.programs):
            if existing.id == program.id:
                self.programs[i] = program
                self.save()
                return program
        self.programs.append(program)
        self.save()
        return program

    def add_reminder(self, text: str, due: str) -> dict:
        reminder = {"text": text, "due": due, "done": False,
                    "created": _now().isoformat()}
        self.reminders.append(reminder)
        self.save()
        return reminder


def build_brief(store: Store, today: datetime | None = None) -> dict:
    today = today or _now()
    ranked = sorted(
        ({"program": asdict(p), "score": score_program(p, today)} for p in store.programs),
        key=lambda r: r["score"], reverse=True)
    soon = []
    for p in store.programs:
        if not p.deadline or p.status == "closed":
            continue
        try:
            days = (datetime.fromisoformat(p.deadline).date() - today.date()).days
        except ValueError:
            continue
        if 0 <= days <= 3:
            soon.append({"name": p.name, "deadline": p.deadline, "days_left": days})
    waiting = [p.name for p in store.programs if p.status in ("submitted", "waiting")]
    due_reminders = [r for r in store.reminders
                     if not r.get("done") and r.get("due", "") <= today.date().isoformat()]
    brief = {
        "date": today.date().isoformat(),
        "generated_at": today.isoformat(),
        "top": ranked[:5],
        "deadlines_72h": soon,
        "waiting_replies": waiting,
        "due_reminders": due_reminders,
        "totals": {
            "programs": len(store.programs),
            "open": sum(1 for p in store.programs if p.status != "closed"),
            "nominal_reward_usd": sum(p.reward_usd for p in store.programs if p.status != "closed"),
        },
    }
    store.briefs.append(brief)
    store.save()
    return brief


class PineconeConnector:
    """Talks to Pinecone only through the Sprites gateway.

    Discovery: GET /v1/gateway/list. The gateway injects the credential;
    this process never sees or stores a Pinecone API key. Every failure
    is reported, never faked: status() returns the real state.
    """

    def __init__(self, list_url: str = GATEWAY_LIST_URL, timeout: float = 1.5):
        self.list_url = list_url
        self.timeout = timeout
        self.base_url: str | None = None
        self.state = "unknown"
        self.detail = ""

    def discover(self) -> dict:
        if self.state != "unknown":
            return self.status()
        try:
            req = urllib.request.Request(self.list_url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # gateway absent locally: honest fallback
            self.state, self.detail = "unavailable", f"gateway list failed: {exc}"
            return self.status()
        entries = payload if isinstance(payload, list) else (payload.get("connections") or payload.get("connectors", []))
        for entry in entries:
            blob = json.dumps(entry).lower()
            if "pinecone" in blob:
                self.base_url = (entry.get("gateway_base_url") or entry.get("base_url")
                                 or entry.get("url") or entry.get("gateway_url")
                                 or (f"http://sprite.internal/v1/gateway/pinecone/{entry['id']}"
                                     if entry.get("id") else None))
                self.state = "connected" if self.base_url else "listed-no-url"
                self.detail = "Pinecone connector discovered via Sprites gateway"
                return self.status()
        self.state, self.detail = "not-attached", "no Pinecone connector attached to this Sprite"
        return self.status()

    def remember_brief(self, brief: dict) -> dict:
        """Embed + upsert the brief summary via the connector, if live."""
        if self.state == "unknown":
            self.discover()
        if not self.base_url:
            return {"stored": "local-only", "connector": self.status()}
        text = (f"Radar brief {brief['date']}: {brief['totals']['open']} open programs, "
                f"top: {', '.join(t['program']['name'] for t in brief['top'][:3])}")
        try:
            embed_req = urllib.request.Request(
                self.base_url.rstrip("/") + "/inference/embed",
                data=json.dumps({"model": "multilingual-e5-large",
                                 "inputs": [text],
                                 "parameters": {"input_type": "passage"}}).encode(),
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(embed_req, timeout=self.timeout) as resp:
                vectors = json.loads(resp.read().decode())["data"][0]["values"]
            upsert_req = urllib.request.Request(
                self.base_url.rstrip("/") + "/indexes/radarsweater/upsert",
                data=json.dumps({"vectors": [{
                    "id": f"brief-{brief['date']}", "values": vectors,
                    "metadata": {"date": brief["date"], "text": text}}]}).encode(),
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(upsert_req, timeout=self.timeout) as resp:
                resp.read()
            return {"stored": "pinecone-connector", "connector": self.status()}
        except Exception as exc:
            return {"stored": "local-only", "error": str(exc), "connector": self.status()}

    def status(self) -> dict:
        return {"provider": "pinecone", "state": self.state,
                "detail": self.detail, "key_on_sprite": False}


# ---------------------------------------------------------------- chat ----
LLM_PROVIDERS = ("gemini", "openai", "anthropic", "cerebras", "ollama",
                 "fireworks", "parasail", "baseten", "opencode_console")
# Verified live 2026-12-26 via the gateway: gemini-2.0-flash is retired
# (HTTP 404) and gemini-3.1-pro-preview is quota-blocked on the free key
# (HTTP 429); these flash-lite models answer on the free tier.
GEMINI_MODELS = ("gemini-3.5-flash-lite", "gemini-flash-lite-latest",
                 "gemini-3.1-flash-lite")


class LLMConnector:
    """Discovers a chat LLM connector on the Sprites gateway, if one is
    attached. No key ever enters the Sprite; without a connector the chat
    runs in honest local retrieval mode."""

    def __init__(self, list_url: str = "http://sprite.internal/v1/gateway/list",
                 timeout: float = 6.0):
        self.list_url = list_url
        self.timeout = timeout
        self.provider: str | None = None
        self.base_url: str | None = None
        self.state = "unknown"
        self.detail = ""
        self.model: str | None = None
        self.last_error = ""

    def discover(self) -> dict:
        if self.state != "unknown":
            return self.status()
        try:
            req = urllib.request.Request(self.list_url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            self.state, self.detail = "unavailable", f"gateway list failed: {exc}"
            return self.status()
        entries = payload if isinstance(payload, list) else (
            payload.get("connections") or payload.get("connectors", []))
        for entry in entries:
            provider = str(entry.get("provider", "")).lower()
            if provider in LLM_PROVIDERS:
                self.provider = provider
                self.base_url = (entry.get("gateway_base_url") or entry.get("base_url")
                                 or entry.get("url") or entry.get("gateway_url")
                                 or (f"http://sprite.internal/v1/gateway/{provider}/{entry['id']}"
                                     if entry.get("id") else None))
                self.state = "connected" if self.base_url else "listed-no-url"
                self.detail = f"{provider} connector discovered via Sprites gateway"
                return self.status()
        self.state = "not-attached"
        self.detail = ("no LLM connector attached; attach Gemini/OpenAI/Anthropic/"
                       "Cerebras/Ollama in the Fly dashboard to enable model chat")
        return self.status()

    def status(self) -> dict:
        return {"provider": self.provider, "state": self.state,
                "detail": self.detail, "key_on_sprite": False,
                "model": self.model, "last_error": self.last_error}

    def complete(self, system: str, message: str) -> str | None:
        """Best-effort chat completion through the gateway. Returns None on
        any failure so the caller can fall back honestly."""
        if self.state == "unknown":
            self.discover()
        if not self.base_url:
            return None
        base = self.base_url.rstrip("/")
        try:
            if self.provider == "gemini":
                # Free-tier friendly models first; retired/quota models fall
                # through to the next name instead of killing the chat.
                errors = []
                for model in GEMINI_MODELS:
                    url = base + f"/v1beta/models/{model}:generateContent"
                    body = {"systemInstruction": {"parts": [{"text": system}]},
                            "contents": [{"parts": [{"text": message}]}],
                            "generationConfig": {"maxOutputTokens": 2048,
                                                 "temperature": 0.4}}
                    req = urllib.request.Request(
                        url, data=json.dumps(body).encode(),
                        headers={"Content-Type": "application/json"})
                    try:
                        with urllib.request.urlopen(req, timeout=30) as resp:
                            data = json.loads(resp.read().decode())
                        parts = data["candidates"][0]["content"]["parts"]
                        text = "".join(part.get("text", "") for part in parts).strip()
                        if not text:
                            raise ValueError(f"empty reply: {str(data)[:160]}")
                        self.model, self.last_error = model, ""
                        return text
                    except urllib.error.HTTPError as exc:
                        detail = exc.read().decode("utf-8", "replace")[:160]
                        errors.append(f"{model}: HTTP {exc.code} {detail}")
                    except Exception as exc:
                        errors.append(f"{model}: {exc}")
                self.last_error = " | ".join(errors)
                print(f"[llm] gemini failed: {self.last_error}", flush=True)
                return None
            if self.provider == "anthropic":
                url = base + "/v1/messages"
                body = {"model": "claude-sonnet-4-5", "max_tokens": 600,
                        "system": system,
                        "messages": [{"role": "user", "content": message}]}
                req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                             headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    data = json.loads(resp.read().decode())
                return data["content"][0]["text"]
            # OpenAI-compatible providers
            models = {"cerebras": "gpt-oss-120b", "ollama": "gpt-oss:20b",
                      "fireworks": "accounts/fireworks/models/gpt-oss-120b"}
            url = base + "/v1/chat/completions"
            body = {"model": models.get(self.provider or "", "gpt-4o-mini"),
                    "messages": [{"role": "system", "content": system},
                                 {"role": "user", "content": message}]}
            req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode())
            return data["choices"][0]["message"]["content"]
        except Exception as exc:
            self.last_error = str(exc)
            print(f"[llm] {self.provider} failed: {exc}", flush=True)
            return None


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def recall_briefs(store: Store, connector: PineconeConnector | None,
                  message: str, limit: int = 3) -> list[str]:
    """Semantic recall via Pinecone when live; keyword recall over local
    briefs otherwise. Returns brief summary texts, never invented."""
    if connector is not None:
        if connector.state == "unknown":
            connector.discover()
        if connector.base_url:
            try:
                embed_req = urllib.request.Request(
                    connector.base_url.rstrip("/") + "/inference/embed",
                    data=json.dumps({"model": "multilingual-e5-large",
                                     "inputs": [message],
                                     "parameters": {"input_type": "query"}}).encode(),
                    headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(embed_req, timeout=connector.timeout) as resp:
                    vector = json.loads(resp.read().decode())["data"][0]["values"]
                query_req = urllib.request.Request(
                    connector.base_url.rstrip("/") + "/indexes/radarsweater/query",
                    data=json.dumps({"vector": vector, "topK": limit,
                                     "includeMetadata": True}).encode(),
                    headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(query_req, timeout=connector.timeout) as resp:
                    matches = json.loads(resp.read().decode()).get("matches", [])
                texts = [m["metadata"]["text"] for m in matches
                         if m.get("metadata", {}).get("text")]
                if texts:
                    return texts
            except Exception:
                pass  # fall through to local recall, honestly
    wanted = _tokens(message)
    scored = []
    for brief in store.briefs:
        text = (f"Radar brief {brief['date']}: {brief['totals']['open']} open programs, "
                f"top: {', '.join(t['program']['name'] for t in brief['top'][:3])}")
        scored.append((len(wanted & _tokens(text)), text))
    scored.sort(key=lambda s: s[0], reverse=True)
    return [t for score, t in scored[:limit] if score > 0] or [t for _, t in scored[:1]]


def _fmt_usd(value: float) -> str:
    return f"${value:,.0f}"


def chat_answer(store: Store, pinecone: PineconeConnector | None,
                llm: LLMConnector | None, message: str,
                today: datetime | None = None) -> dict:
    """Answer a chat question from live program data + brief memory.

    Uses a real LLM through the Sprites gateway when one is attached;
    otherwise composes a retrieval answer and labels it as such."""
    today = today or _now()
    message = (message or "").strip()
    if not message:
        return {"answer": "Ask me about your programs, deadlines, rewards or reminders.",
                "mode": "local retrieval", "sources": []}
    brief = build_brief(store, today)
    recalled = list(dict.fromkeys(recall_briefs(store, pinecone, message)))
    ranked = sorted(store.programs, key=lambda p: score_program(p, today), reverse=True)
    open_programs = [p for p in ranked if p.status != "closed"]
    context_lines = [
        f"Today {brief['date']}. {brief['totals']['open']} open programs, "
        f"nominal rewards {_fmt_usd(brief['totals']['nominal_reward_usd'])}.",
        "Ranked programs: " + "; ".join(
            f"{p.name} ({_fmt_usd(p.reward_usd)}, {p.status}, score {score_program(p, today)}"
            + (f", deadline {p.deadline}" if p.deadline else "") + ")"
            for p in open_programs[:8]),
        "Deadlines within 72h: " + (", ".join(
            f"{d['name']} in {d['days_left']} day(s)" for d in brief["deadlines_72h"])
            or "none"),
        "Waiting for replies: " + (", ".join(brief["waiting_replies"]) or "none"),
        "Due reminders: " + (", ".join(r["text"] for r in brief["due_reminders"]) or "none"),
        "Memory: " + " | ".join(recalled),
    ]
    context = "\n".join(context_lines)

    if llm is not None:
        system = ("You are RadarSweater, a personal bug-bounty radar agent. "
                  "Answer briefly and concretely using only this live data; "
                  "never invent programs, rewards or deadlines.\n" + context)
        reply = llm.complete(system, message)
        if reply:
            return {"answer": reply.strip(), "mode": f"llm:{llm.provider}",
                    "sources": recalled}

    # Local retrieval mode: intent-matched answer composed from real data.
    low = message.lower()
    parts: list[str] = []
    if any(w in low for w in ("deadline", "due", "soon", "urgent", "son tarih", "acil")):
        if brief["deadlines_72h"]:
            parts.append("Deadlines inside 72 hours: " + "; ".join(
                f"{d['name']} — {d['days_left']} day(s) left ({d['deadline']})"
                for d in brief["deadlines_72h"]) + ".")
        else:
            dated = [p for p in open_programs if p.deadline]
            if dated:
                nxt = min(dated, key=lambda p: p.deadline)
                parts.append(f"Nothing is due inside 72 hours. Next deadline: "
                             f"{nxt.name} on {nxt.deadline}.")
            else:
                parts.append("No open program has a deadline set.")
    if any(w in low for w in ("waiting", "reply", "replies", "cevap", "bekleyen")):
        parts.append("Waiting for replies: " +
                     (", ".join(brief["waiting_replies"]) or "nobody right now") + ".")
    if any(w in low for w in ("reward", "money", "worth", "total", "ödül", "para", "kazanç")):
        parts.append(f"Nominal rewards across {brief['totals']['open']} open programs: "
                     f"{_fmt_usd(brief['totals']['nominal_reward_usd'])}. "
                     "That is the published ceiling sum, not expected income.")
    if any(w in low for w in ("top", "best", "first", "priority", "rank", "öncelik", "en iyi")):
        if open_programs:
            top = open_programs[0]
            parts.append(f"Top priority right now: {top.name} "
                         f"({_fmt_usd(top.reward_usd)}, {top.status}, "
                         f"score {score_program(top, today)}). "
                         "Ranking weighs reward, freshness and deadline pressure.")
    if any(w in low for w in ("reminder", "remind", "hatırlat")):
        parts.append("Due reminders: " +
                     (", ".join(r["text"] for r in brief["due_reminders"])
                      or "none due") + ".")
    if not parts:
        # Program-name lookup, else a grounded summary.
        hits = [p for p in ranked if _tokens(p.name) & _tokens(message)
                and len(_tokens(p.name) & _tokens(message)) >= max(1, len(_tokens(p.name)) - 1)]
        if hits:
            for p in hits[:3]:
                parts.append(f"{p.name}: {_fmt_usd(p.reward_usd)}, status {p.status}, "
                             f"channel {p.channel or 'unset'}"
                             + (f", deadline {p.deadline}" if p.deadline else "")
                             + (f". {p.notes}" if p.notes else ""))
        else:
            parts.append(f"You have {brief['totals']['open']} open programs worth "
                         f"{_fmt_usd(brief['totals']['nominal_reward_usd'])} nominal. "
                         + (f"Top of the radar: {open_programs[0].name} "
                            f"({_fmt_usd(open_programs[0].reward_usd)}). "
                            if open_programs else "")
                         + "Ask me about deadlines, rewards, waiting replies or a program by name.")
    if recalled:
        parts.append("From memory: " + recalled[0])
    return {"answer": " ".join(parts), "mode": "local retrieval", "sources": recalled}
