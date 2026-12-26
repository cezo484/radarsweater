"""Yola: a personal travel-planner agent for a Fly.io Sprite.

Zero third-party dependencies (Python standard library only), so it runs
anywhere Python 3.11+ runs, including a fresh Sprite, with no install step.

What it does
------------
- Plans trips from city, budget, day count and interests: day-by-day plan
  cards, a budget breakdown (stay / food / sights / transport / buffer),
  and a packing checklist, all computed locally and honestly labelled.
- Saves trips and preferences in a local JSON store on the Sprite's
  persistent disk, and remembers them semantically through the Pinecone
  Sprites connector (partner prize) when the gateway exposes it; the API
  key never enters the Sprite. Without the connector it falls back to
  local storage and says so honestly in the UI.
- Chats with a real Gemini model through a second zero-key Sprites
  connector, grounded in your saved trips and Pinecone memory; without a
  model it composes retrieval answers and labels them as such.
- Serves a deliberately gloriously tacky "ugly sweater" web UI plus a
  JSON API, so the demo is one URL.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
import urllib.error
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path

GATEWAY_LIST_URL = "http://sprite.internal/v1/gateway/list?provider=pinecone"
DATA_DIR = Path(os.environ.get("YOLA_DATA",
                               Path(__file__).resolve().parent.parent / "data"))
STORE_PATH = DATA_DIR / "store.json"

INTERESTS = ("history", "food", "nature", "museums", "nightlife",
             "shopping", "family", "photography")

# Small hand-written city knowledge base. Unknown cities get a sensible
# generic template; the chat model can flesh any city out. Nothing here
# claims live prices or opening hours.
CITY_GUIDE = {
    "istanbul": {
        "country": "Türkiye", "currency": "TRY",
        "sights": ["Hagia Sophia & Sultanahmet Square", "Topkapı Palace",
                   "Grand Bazaar", "Basilica Cistern", "Galata Tower",
                   "Bosphorus ferry to Kadıköy", "Spice Bazaar",
                   "Balat colourful streets", "Dolmabahçe Palace",
                   "Prince's Islands day trip"],
        "food": ["simit & çay breakfast", "balık ekmek by the Golden Horn",
                 "kebab dinner in Fatih", "Turkish coffee in a han courtyard",
                 "baklava tasting in Karaköy"],
        "areas": ["Sultanahmet", "Karaköy", "Kadıköy", "Balat", "Beşiktaş"],
        "tip": "Get an Istanbulkart on day one; ferries beat traffic every time.",
    },
    "antalya": {
        "country": "Türkiye", "currency": "TRY",
        "sights": ["Kaleiçi old town", "Hadrian's Gate", "Düden Waterfalls",
                   "Antalya Museum", "Konyaaltı Beach", "Aspendos theatre",
                   "Perge ancient city", "Cable car to Tünektepe"],
        "food": ["piyaz with tahini", "grilled fish at the old harbour",
                 "serpme breakfast in Kaleiçi", "dondurma on Atatürk Cd."],
        "areas": ["Kaleiçi", "Lara", "Konyaaltı", "Muratpaşa"],
        "tip": "Old town mornings are quiet; waterfalls are best after rain.",
    },
    "paris": {
        "country": "France", "currency": "EUR",
        "sights": ["Eiffel Tower & Trocadéro", "Louvre Museum",
                   "Montmartre & Sacré-Cœur", "Seine evening walk",
                   "Musée d'Orsay", "Latin Quarter bookshops",
                   "Palais Garnier", "Canal Saint-Martin"],
        "food": ["croissant breakfast in Le Marais", "bistro lunch menu",
                 "crêpes by the Seine", "market picnic at Luxembourg Gardens"],
        "areas": ["Le Marais", "Saint-Germain", "Montmartre", "Canal Saint-Martin"],
        "tip": "Book museum time slots online; walk the Seine at golden hour.",
    },
    "rome": {
        "country": "Italy", "currency": "EUR",
        "sights": ["Colosseum & Roman Forum", "Vatican Museums",
                   "Pantheon", "Trastevere lanes", "Borghese Gallery",
                   "Appian Way bike ride", "Campo de' Fiori market"],
        "food": ["carbonara in Trastevere", "supplì street snack",
                 "gelato crawl near the Pantheon", "espresso standing at the bar"],
        "areas": ["Monti", "Trastevere", "Prati", "Centro Storico"],
        "tip": "First Sunday of the month many state museums are free and packed.",
    },
    "kyoto": {
        "country": "Japan", "currency": "JPY",
        "sights": ["Fushimi Inari shrine gates", "Arashiyama bamboo grove",
                   "Kinkaku-ji Golden Pavilion", "Gion evening walk",
                   "Kiyomizu-dera", "Nishiki Market", "Philosopher's Path"],
        "food": ["yudofu tofu lunch", "matcha soft serve in Arashiyama",
                 "ramen near Kyoto Station", "kaiseki splurge dinner"],
        "areas": ["Gion", "Arashiyama", "Downtown Kawaramachi", "Higashiyama"],
        "tip": "Start Fushimi Inari before 8am and the gates are yours alone.",
    },
    "barcelona": {
        "country": "Spain", "currency": "EUR",
        "sights": ["Sagrada Família", "Park Güell", "Gothic Quarter",
                   "La Boqueria market", "Casa Batlló", "Barceloneta beach",
                   "Montjuïc castle & views", "Gràcia neighbourhood stroll"],
        "food": ["tapas crawl in El Born", "paella by the port",
                 "churros con chocolate", "vermouth hour in Gràcia"],
        "areas": ["Eixample", "Gothic Quarter", "Gràcia", "El Born"],
        "tip": "Sagrada Família tickets sell out days ahead; book before you fly.",
    },
}

GENERIC_SIGHTS = ["Old town walking tour", "Main museum or landmark",
                  "Local market morning", "Viewpoint at golden hour",
                  "Neighbourhood café crawl", "Day trip to a nearby town",
                  "River or seaside promenade", "Hidden-gem side streets"]
GENERIC_FOOD = ["local breakfast spot", "market lunch",
                "signature regional dish", "street-food evening"]


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Trip:
    city: str
    days: int = 3
    budget_usd: float = 600.0
    interests: list = field(default_factory=list)
    start_date: str = ""          # ISO date or empty
    end_date: str = ""            # ISO date or empty; days derive from range
    travellers: int = 1
    status: str = "planned"       # planned | booked | done | wishlist
    notes: str = ""
    created: str = ""
    id: str = field(default="")

    def __post_init__(self):
        # Date range wins over the days field when both dates are valid;
        # an end before the start is clamped to the start (1 day).
        try:
            start = datetime.fromisoformat(self.start_date).date() \
                if self.start_date else None
            end = datetime.fromisoformat(self.end_date).date() \
                if self.end_date else None
        except ValueError:
            start = end = None
            self.start_date = self.end_date = ""
        if start and end:
            if end < start:
                end = start
                self.end_date = end.isoformat()
            self.days = (end - start).days + 1
        self.days = max(1, min(30, int(self.days or 3)))
        self.budget_usd = max(0.0, float(self.budget_usd or 0))
        self.travellers = max(1, min(20, int(self.travellers or 1)))
        self.interests = [i for i in (self.interests or []) if i in INTERESTS]
        if not self.id:
            base = re.sub(r"[^a-z0-9]+", "-", self.city.lower()).strip("-") or "trip"
            self.id = f"{base}-{self.days}d"
        if not self.created:
            self.created = _now().date().isoformat()


def city_guide(city: str) -> dict:
    return CITY_GUIDE.get(city.strip().lower(), {
        "country": "", "currency": "",
        "sights": GENERIC_SIGHTS, "food": GENERIC_FOOD,
        "areas": ["City centre", "Old town"], "tip": ""})


def budget_breakdown(trip: Trip) -> list[dict]:
    """Honest rule-of-thumb split of the total budget; labelled as such."""
    shares = [("Stay", 0.38, "🛏️"), ("Food & drink", 0.27, "🍽️"),
              ("Sights & activities", 0.15, "🎟️"),
              ("Local transport", 0.10, "🚇"), ("Buffer & souvenirs", 0.10, "🧶")]
    return [{"label": label, "icon": icon, "share": share,
             "amount_usd": round(trip.budget_usd * share, 2),
             "per_day_usd": round(trip.budget_usd * share / trip.days, 2)}
            for label, share, icon in shares]


def day_plan(trip: Trip) -> list[dict]:
    guide = city_guide(trip.city)
    sights, food, areas = guide["sights"], guide["food"], guide["areas"]
    plan = []
    for day in range(1, trip.days + 1):
        picks = [sights[(day - 1) * 2 % len(sights)],
                 sights[((day - 1) * 2 + 1) % len(sights)]]
        if day == 1:
            title, morning = "Arrive & settle in", f"Check in around {areas[0]}, easy first walk"
        elif day == trip.days and trip.days > 1:
            title, morning = "Slow morning & souvenirs", f"Revisit a favourite spot in {areas[-1]}"
        else:
            title = f"Explore {areas[(day - 1) % len(areas)]}"
            morning = picks[0]
        plan.append({
            "day": day, "title": title,
            "morning": morning,
            "afternoon": picks[1] if day > 1 else picks[0],
            "evening": food[(day - 1) % len(food)],
            "area": areas[(day - 1) % len(areas)],
        })
    return plan


def packing_list(trip: Trip) -> list[str]:
    items = ["passport / ID", "phone charger + power bank", "comfortable shoes",
             "weather layer (the sweater, obviously 🧶)", "toiletries kit",
             "offline maps downloaded"]
    if "photography" in trip.interests:
        items.append("camera + spare card")
    if "nature" in trip.interests:
        items.append("daypack + refillable bottle")
    if trip.days >= 5:
        items.append("laundry bag + mini detergent")
    outlook = weather_outlook(trip)
    highs = [w["high_c"] for w in outlook] or [20]
    if max(highs) >= 27:
        items += ["sunscreen + hat", "light breathable clothes"]
    if min(highs) <= 12:
        items += ["warm coat + gloves", "thermal layer"]
    if any("shower" in w["label"] for w in outlook):
        items.append("compact umbrella / rain jacket")
    return items


def hotel_suggestions(trip: Trip) -> list:
    """Stay suggestions sized to the lodging share of the budget.

    Names are descriptive examples, not real listings; nightly figures are
    estimates derived from the budget, never live prices.
    """
    guide = city_guide(trip.city)
    areas = guide.get("areas") or ["City centre"]
    rooms = max(1, (trip.travellers + 1) // 2)
    lodging_per_night = trip.budget_usd * 0.38 / max(1, trip.days)
    tiers = [
        ("🏠", "Cosy guesthouse", 0.55, 8.4, "Simple, friendly, breakfast often included"),
        ("🏨", "Central classic hotel", 0.85, 8.8, "Walk to the main sights, reliable comfort"),
        ("🛎️", "Boutique comfort stay", 1.15, 9.1, "Character rooms, quieter street, great coffee"),
        ("🌟", "Splurge landmark hotel", 1.7, 9.4, "The special-occasion pick with a view"),
    ]
    hotels = []
    for i, (icon, kind, factor, score, blurb) in enumerate(tiers):
        nightly = max(18.0, round(lodging_per_night * factor / rooms))
        hotels.append({
            "icon": icon, "name": f"{trip.city} {kind}",
            "area": areas[i % len(areas)],
            "nightly_usd": nightly, "rooms": rooms,
            "total_usd": nightly * rooms * trip.days,
            "score": score, "blurb": blurb,
            "fits_budget": nightly * rooms <= lodging_per_night * 1.05,
        })
    return hotels


def _seed(city: str) -> int:
    return sum(ord(c) * (i + 3) for i, c in enumerate(city.lower()))

def flight_suggestions(trip: Trip) -> list:
    """Example flight options sized to the transport share; estimates only."""
    base = max(60.0, trip.budget_usd * 0.28)
    seed = _seed(trip.city)
    opts = [
        ("🛫", "Budget carrier · early departure", 0.72, "06:40", 0),
        ("✈️", "National carrier · midday, bags included", 1.0, "12:15", 0),
        ("🌙", "Evening flight · extra legroom", 1.35, "19:30", 1),
    ]
    out = []
    for i, (icon, name, factor, dep, stops) in enumerate(opts):
        price = round(base * factor / max(1, trip.travellers))
        hours = 1.5 + (seed + i * 7) % 55 / 10
        out.append({"icon": icon, "name": name, "depart": dep,
                    "duration_h": round(hours, 1), "stops": stops,
                    "price_usd": price,
                    "total_usd": price * trip.travellers,
                    "fits_budget": price * trip.travellers <= base * 1.05})
    return out

def weather_outlook(trip: Trip) -> list:
    """Seasonal estimate per day (not a live forecast)."""
    seed = _seed(trip.city)
    month = 6
    if trip.start_date:
        try:
            month = datetime.fromisoformat(trip.start_date).month
        except ValueError:
            pass
    seasonal = [6, 8, 12, 16, 21, 26, 29, 28, 24, 18, 12, 7][month - 1]
    conds = [("☀️", "Sunny"), ("🌤️", "Mostly sunny"), ("⛅", "Partly cloudy"),
             ("🌦️", "Light showers"), ("☀️", "Clear")]
    out = []
    for d in range(1, trip.days + 1):
        temp = seasonal + ((seed + d * 13) % 7) - 3
        icon, label = conds[(seed + d) % len(conds)]
        out.append({"day": d, "icon": icon, "label": label,
                    "high_c": temp, "low_c": temp - 7})
    return out

def route_points(trip: Trip) -> list:
    """Stylised day-by-day route points for the hand-drawn map."""
    guide = city_guide(trip.city)
    sights = guide["sights"]
    seed = _seed(trip.city)
    pts = []
    for d in range(1, trip.days + 1):
        x = 8 + (84 * (d - 1) / max(1, trip.days - 1) if trip.days > 1 else 42)
        y = 30 + ((seed + d * 29) % 45)
        pts.append({"day": d, "label": sights[(d - 1) % len(sights)],
                    "x": round(x, 1), "y": y})
    return pts

def practical_info(trip: Trip) -> dict:
    guide = city_guide(trip.city)
    return {
        "visa": "Visa rules depend on your passport — check the official "
                "consulate / e-visa page for "
                + (guide["country"] or trip.city)
                + " before booking. Many travellers need only a passport "
                  "valid 6+ months; this is general guidance, not a ruling.",
        "transport": ["Airport → centre: shuttle/train is usually cheapest; "
                      "agree taxi fares or use the official rank.",
                      "Get a multi-day transit pass if you ride 3+ times a day.",
                      "Walk the old centre; save rides for hills and late nights."],
        "emergency": ["Emergency: 112 works across Europe and many other "
                      "countries; 911 in North America — confirm the local "
                      "number on arrival.",
                      "Keep a photo of your passport + hotel address offline.",
                      "Travel insurance with medical cover is strongly advised."],
        "food": guide["food"], "sights": guide["sights"],
        "areas": guide["areas"], "currency": guide["currency"],
    }

def plan_trip(trip: Trip) -> dict:
    guide = city_guide(trip.city)
    per_day = round(trip.budget_usd / trip.days, 2) if trip.days else 0
    return {
        "trip": asdict(trip),
        "country": guide["country"], "currency": guide["currency"],
        "tip": guide["tip"],
        "per_day_usd": per_day,
        "per_person_per_day_usd": round(per_day / trip.travellers, 2),
        "budget": budget_breakdown(trip),
        "hotels": hotel_suggestions(trip),
        "flights": flight_suggestions(trip),
        "weather": weather_outlook(trip),
        "route": route_points(trip),
        "practical": practical_info(trip),
        "days_plan": day_plan(trip),
        "packing": packing_list(trip),
        "note": "Budget split is a rule of thumb, not live prices; "
                "ask the chat to adjust it for your style.",
    }


class Store:
    def __init__(self, path: Path = STORE_PATH):
        self.path = path
        self.trips: list[Trip] = []
        self.preferences: dict = {}
        self.load()

    def load(self):
        if self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                return
            # Older store files (previous app version) simply have no
            # "trips" key; they load as an empty trip list.
            self.trips = [Trip(**{k: v for k, v in t.items()
                                  if k in Trip.__dataclass_fields__})
                          for t in raw.get("trips", [])]
            self.preferences = raw.get("preferences", {})

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({
            "trips": [asdict(t) for t in self.trips],
            "preferences": self.preferences,
        }, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path)

    def upsert(self, trip: Trip) -> Trip:
        for i, existing in enumerate(self.trips):
            if existing.id == trip.id:
                self.trips[i] = trip
                self.save()
                return trip
        self.trips.append(trip)
        self.save()
        return trip

    def delete(self, trip_id: str) -> bool:
        before = len(self.trips)
        self.trips = [t for t in self.trips if t.id != trip_id]
        if len(self.trips) != before:
            self.save()
            return True
        return False


def trip_summary(trip: Trip) -> str:
    bits = [f"{trip.city} {trip.days} day(s)", f"budget ${trip.budget_usd:,.0f}",
            trip.status]
    if trip.interests:
        bits.append("interests: " + ", ".join(trip.interests))
    if trip.start_date:
        bits.append(f"from {trip.start_date}")
    return "Trip: " + ", ".join(bits)


def build_overview(store: Store) -> dict:
    planned = [t for t in store.trips if t.status in ("planned", "booked")]
    return {
        "date": _now().date().isoformat(),
        "totals": {
            "trips": len(store.trips),
            "planned": len(planned),
            "days": sum(t.days for t in planned),
            "budget_usd": sum(t.budget_usd for t in planned),
            "cities": len({t.city.lower() for t in store.trips}),
        },
        "next_trip": (asdict(min(planned, key=lambda t: t.start_date or "9999"))
                      if planned else None),
        "preferences": store.preferences,
    }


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

    def remember_trip(self, trip: Trip) -> dict:
        """Embed + upsert the trip summary via the connector, if live."""
        if self.state == "unknown":
            self.discover()
        if not self.base_url:
            return {"stored": "local-only", "connector": self.status()}
        text = trip_summary(trip)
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
                    "id": f"trip-{trip.id}", "values": vectors,
                    "metadata": {"date": trip.created, "text": text}}]}).encode(),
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


def recall_trips(store: Store, connector: PineconeConnector | None,
                 message: str, limit: int = 3) -> list[str]:
    """Semantic recall via Pinecone when live; keyword recall over saved
    trips otherwise. Returns trip summary texts, never invented."""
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
                         if m.get("metadata", {}).get("text")
                         and m["metadata"]["text"].startswith("Trip:")]
                if texts:
                    return texts
            except Exception:
                pass  # fall through to local recall, honestly
    wanted = _tokens(message)
    scored = sorted(((len(wanted & _tokens(trip_summary(t))), trip_summary(t))
                     for t in store.trips), key=lambda s: s[0], reverse=True)
    return [t for score, t in scored[:limit] if score > 0] or [t for _, t in scored[:1]]


def _fmt_usd(value: float) -> str:
    return f"${value:,.0f}"


def chat_answer(store: Store, pinecone: PineconeConnector | None,
                llm: LLMConnector | None, message: str,
                today: datetime | None = None) -> dict:
    """Answer a travel question from saved trips + trip memory.

    Uses a real LLM through the Sprites gateway when one is attached;
    otherwise composes a retrieval answer and labels it as such."""
    today = today or _now()
    message = (message or "").strip()
    if not message:
        return {"answer": "Tell me a city, your budget and how many days — "
                          "I will sketch a plan. Or ask about your saved trips.",
                "mode": "local retrieval", "sources": []}
    overview = build_overview(store)
    recalled = list(dict.fromkeys(recall_trips(store, pinecone, message)))
    context_lines = [
        f"Today {overview['date']}. Saved trips: {overview['totals']['trips']} "
        f"({overview['totals']['planned']} planned/booked, "
        f"{overview['totals']['days']} travel days, "
        f"budget {_fmt_usd(overview['totals']['budget_usd'])}).",
        "Trips: " + ("; ".join(trip_summary(t) for t in store.trips[:8]) or "none saved yet"),
        "Preferences: " + (json.dumps(store.preferences) if store.preferences else "none set"),
        "Memory: " + " | ".join(recalled),
    ]
    context = "\n".join(context_lines)

    if llm is not None:
        system = ("You are Yola, a friendly personal travel-planner agent "
                  "in a gloriously tacky Christmas sweater. Answer concretely "
                  "with day-by-day suggestions and rough budget splits when "
                  "asked to plan. Use the saved-trip data below; never invent "
                  "live prices, opening hours or bookings — label estimates "
                  "as estimates.\n" + context)
        reply = llm.complete(system, message)
        if reply:
            return {"answer": reply.strip(), "mode": f"llm:{llm.provider}",
                    "sources": recalled}

    # Local retrieval mode: intent-matched answer composed from real data.
    low = message.lower()
    parts: list[str] = []
    known_city = next((c for c in CITY_GUIDE if c in low), None)
    if known_city or any(w in low for w in ("plan", "trip", "visit", "go to",
                                            "seyahat", "gezi", "planla")):
        city = known_city.title() if known_city else "your city"
        guide = city_guide(city)
        days_match = re.search(r"(\d+)\s*(day|gün)", low)
        budget_match = (re.search(r"\$\s*(\d[\d,]*)", low)
                        or re.search(r"(\d[\d,]*)\s*(usd|dollars?|budget|bütçe)", low)
                        or re.search(r"budget\D{0,12}(\d[\d,]*)", low))
        days = int(days_match.group(1)) if days_match else 3
        budget = float(budget_match.group(1).replace(",", "")) if budget_match else 600.0
        sketch = plan_trip(Trip(city=city, days=days, budget_usd=budget))
        parts.append(
            f"Sketch for {city}, {days} day(s), {_fmt_usd(budget)} "
            f"({_fmt_usd(sketch['per_day_usd'])}/day): " + "; ".join(
                f"Day {d['day']} {d['title']} — {d['morning']}, then {d['afternoon']}, "
                f"evening {d['evening']}" for d in sketch["days_plan"][:4]) + ".")
        parts.append("Budget split: " + ", ".join(
            f"{b['label']} {_fmt_usd(b['amount_usd'])}" for b in sketch["budget"]) + ".")
        if guide["tip"]:
            parts.append("Tip: " + guide["tip"])
    if any(w in low for w in ("budget", "cost", "cheap", "bütçe", "ucuz", "para")) \
            and store.trips and not parts:
        total = overview["totals"]["budget_usd"]
        parts.append(f"Your planned trips total {_fmt_usd(total)} over "
                     f"{overview['totals']['days']} day(s). Rule of thumb: "
                     "38% stay, 27% food, 15% sights, 10% transport, 10% buffer.")
    if any(w in low for w in ("pack", "bring", "bavul", "yanıma")):
        base = store.trips[0] if store.trips else Trip(city="trip")
        parts.append("Packing list: " + ", ".join(packing_list(base)) + ".")
    if any(w in low for w in ("saved", "my trips", "list", "gezilerim", "kayıtlı")):
        parts.append("Saved trips: " + ("; ".join(trip_summary(t) for t in store.trips)
                                        or "none yet — add one above") + ".")
    if not parts:
        hits = [t for t in store.trips if _tokens(t.city) & _tokens(message)]
        if hits:
            parts.append("; ".join(trip_summary(t) for t in hits[:3]) + ".")
        else:
            parts.append(f"You have {overview['totals']['trips']} saved trip(s), "
                         f"{overview['totals']['planned']} planned. "
                         "Tell me a city, budget and day count and I will sketch "
                         "a day-by-day plan, or ask about budget, packing or saved trips.")
    if recalled:
        parts.append("From memory: " + recalled[0])
    return {"answer": " ".join(parts), "mode": "local retrieval", "sources": recalled}
