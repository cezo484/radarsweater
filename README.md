# 🧶 Yola — personal travel planner agent

Built for **Fly.io Hack-mas 2026**. A personal agent that lives on a Fly.io
Sprite: tell it a city, a budget, how many days and what you love, and it
sketches day-by-day plans, splits your budget honestly, builds a packing
checklist, remembers your trips semantically through the **Pinecone
Sprites connector**, and chats back with a real **Gemini** model through a
second connector. No API key ever enters the Sprite.

An elegant, simple travel site with a light ugly-sweater touch: a knitted
stripe, twinkling lights, and Grand Prize quality engineering underneath.
The hero shows a generated airplane photo above sunset clouds (embedded in
`app/plane_image.py`, no external hotlink) with a dashed route line, a plane
flying across, drifting clouds, parallax, and stars that appear in dark
mode. Every visit features six random cities drawn from a 24-city pool
across all continents, each card with its own generated photo (embedded
3×2 grids in `app/city_images.py`) — tap one and the plan sketches itself.
Motion
respects `prefers-reduced-motion`.

## Why it wins

- **Real personal agent, real daily job.** Trip planning is scattered
  across tabs, notes and screenshots. Yola turns "3 days in
  Istanbul, $900, food and history" into day cards, a budget breakdown
  and a packing list in one place — and remembers every trip.
- **Zero-key connector memory.** Trips are embedded and upserted to
  Pinecone through the Sprites gateway (`GET /v1/gateway/list` discovery).
  No Pinecone or Gemini key exists on the Sprite, in env, or in this repo.
  If a connector is not attached, the agent says so and falls back to
  local storage/retrieval — it never fakes a connection.
- **Real model chat.** Gemini (`gemini-3.5-flash-lite`, free-tier fallback
  chain) answers grounded in your saved trips and Pinecone memory, with a
  typing indicator and streaming reveal in the UI.
- **Zero dependencies.** Python standard library only. No install step, no
  supply-chain risk, starts instantly on a fresh Sprite and sleeps to $0.
- **Honest numbers.** The budget split is a labelled rule of thumb
  (38% stay, 27% food, 15% sights, 10% transport, 10% buffer), never
  dressed up as live prices. Unit-tested.

## Run it

Locally:

```bash
python3 app/server.py            # http://localhost:8080
python3 tests/test_agent.py      # 7/7 tests
```

On a Sprite:

```bash
sprite create radarsweater && sprite use radarsweater
# attach the Pinecone + Gemini connectors in the Sprites dashboard
sprite console
# inside the Sprite, from this repo:
sprite-env services create --http-port 8080 -- python3 app/server.py
```

## API

| Route | What |
|---|---|
| `GET /` | Elegant travel planner UI |
| `GET /api/overview` | Trip totals + next trip |
| `GET /api/trips` | Saved trips |
| `POST /api/plan` | Sketch a plan (`{trip, save}`), optionally save + remember |
| `POST /api/trips` | Add/update a trip |
| `DELETE /api/trips/<id>` | Delete a trip |
| `POST /api/chat` | Chat with the agent (Gemini via gateway, honest local fallback) |
| `GET /api/connector` | Live Pinecone + LLM connector state, model, last error |
| `GET /health` | Health check |

## Architecture

```
Sprite (persistent disk)
├─ app/agent.py    trip planner, budget split, JSON store, connector clients
├─ app/server.py   stdlib HTTP server, travel UI, JSON API
├─ data/           seed trips + runtime store (gitignored)
└─ tests/          unit tests, no framework needed
        │
        └─ HTTPS via Sprites gateway ─► Pinecone (embed + upsert trip memory)
           (credential held by Fly.io, never on the Sprite)
           └─ HTTPS via Sprites gateway ─► Gemini chat (gemini-3.5-flash-lite,
              free-tier model fallback chain, zero keys on the Sprite)
```

## Security

No secrets in code, env or repo. Connector calls carry no Authorization
header from the agent; the gateway injects the credential. Input is
HTML-escaped in the UI. The store is written atomically.
