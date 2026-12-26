# Hack-mas submission — RadarSweater

## One-liner (submission description)
RadarSweater is a personal bug-bounty radar agent living on a Fly.io Sprite: it ranks fresh bounty programs, warns about 72-hour deadlines, tracks reports waiting for a reply, remembers every daily brief in Pinecone through a zero-key Sprites connector, and answers questions in a chat panel with a typing indicator and streaming replies — grounded in live radar data and Pinecone memory, upgrading to a real LLM automatically when an LLM connector (Gemini/OpenAI/Anthropic/Cerebras/Ollama) is attached. All wrapped in a gloriously tacky ugly-sweater UI with search, filters, stats and dark/light themes.

## Links (fill after deploy)
- Code: https://github.com/cezo484/radarsweater
- Demo: https://radarsweater-calza.sprites.app

## X share draft (account: @melisim001 — show to Mehmet before posting)
🎄 I built RadarSweater for Hack-mas: a personal bug-bounty radar agent living on a @flydotio Sprite. It ranks fresh programs, screams about 72h deadlines, and remembers every daily brief in @pinecone via a zero-key Sprites connector. Grand Prize brain, Ugliest Sweater looks 🧶
Demo: https://radarsweater-calza.sprites.app
Code: https://github.com/cezo484/radarsweater

## Checklist before 2 Jan 2027 11:00 TSİ (midnight PST 1 Jan)
- [x] Fly.io free account (Google sign-in, no card; stop if card required)
- [x] Sprite created, Pinecone connector attached and allowed for the Sprite
- [x] `sprite-env services create --http-port 8080 -- python3 app/server.py`
- [x] Demo URL opens, /api/connector shows connected
- [x] Chat panel live (typing indicator + streaming reveal); LLM connector not attached yet, honest local retrieval mode labelled in UI
- [ ] Code pushed to GitHub (cezo484), no secrets in repo
- [ ] X post from @melisim001 tagging @flydotio (Mehmet approves text/account first)
- [ ] Submission link sent on fly.io/hackmas
