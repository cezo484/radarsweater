# 🎄 RadarSweater — personal bug-bounty radar agent

Built for **Fly.io Hack-mas 2026**. A personal agent that lives on a Fly.io
Sprite, keeps your bug bounty watchlist, ranks fresh programs, warns about
72-hour deadlines, tracks reports waiting for a reply, and remembers every
daily brief semantically through the **Pinecone Sprites connector** — the
API key never enters the Sprite.

Grand Prize quality engineering, Ugliest Sweater looks: the UI is a
gloriously tacky Christmas sweater (Comic Sans, blinking lights, dashed
gold borders) wrapped around a serious zero-dependency agent core.

## Why it wins

- **Real personal agent, real daily job.** Security researchers drown in
  program announcements, deadlines and silent triage queues. RadarSweater
  turns that into one ranked daily brief with reminders.
- **Zero-key connector memory.** Briefs are embedded and upserted to
  Pinecone through the Sprites gateway (`GET /v1/gateway/list` discovery).
  No Pinecone key exists on the Sprite, in env, or in this repo. If the
  connector is not attached, the agent says so and falls back to local
  storage — it never fakes a connection.
- **Zero dependencies.** Python standard library only. No install step, no
  supply-chain risk, starts instantly on a fresh Sprite and sleeps to $0.
- **Honest scoring.** Log-scaled reward + freshness + deadline pressure +
  status; expired and closed programs sink. Unit-tested.

## Run it

Locally:

```bash
python3 app/server.py            # http://localhost:8080
python3 tests/test_agent.py      # 6/6 tests
```

On a Sprite:

```bash
sprite create radarsweater && sprite use radarsweater
# attach the Pinecone connector in the Sprites dashboard and allow this Sprite
sprite console
# inside the Sprite, from this repo:
sprite-env services create --http-port 8080 -- python3 app/server.py
```

## API

| Route | What |
|---|---|
| `GET /` | Ugly-sweater daily brief UI |
| `GET /api/brief` | Ranked brief + connector memory result |
| `GET /api/programs` | Watchlist with scores |
| `POST /api/programs` | Add/update a program |
| `POST /api/reminders` | Add a reminder |
| `POST /api/chat` | Chat with the agent (Gemini via gateway, honest local fallback) |
| `GET /api/connector` | Live Pinecone + LLM connector state, model, last error |
| `GET /health` | Health check |

## Architecture

```
Sprite (persistent disk)
├─ app/agent.py    scoring, brief builder, JSON store, Pinecone connector client
├─ app/server.py   stdlib HTTP server, sweater UI, JSON API
├─ data/           seed watchlist + runtime store (gitignored)
└─ tests/          unit tests, no framework needed
        │
        └─ HTTPS via Sprites gateway ─► Pinecone (embed + upsert brief memory)
           (credential held by Fly.io, never on the Sprite)
           └─ HTTPS via Sprites gateway ─► Gemini chat (gemini-3.5-flash-lite,
              free-tier model fallback chain, zero keys on the Sprite)
```

## Security

No secrets in code, env or repo. Connector calls carry no Authorization
header from the agent; the gateway injects the credential. Input is
HTML-escaped in the UI. The store is written atomically.
