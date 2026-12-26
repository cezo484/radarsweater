# Hack-mas submission — RadarSweater

## One-liner (submission description)
RadarSweater is a personal bug-bounty radar agent living on a Fly.io Sprite: it ranks fresh bounty programs, warns about 72-hour deadlines, tracks reports waiting for a reply, remembers every daily brief in Pinecone through a zero-key Sprites connector, and answers questions in a chat panel with a typing indicator and streaming replies — grounded in live radar data and Pinecone memory, answered by a real Gemini model (gemini-3.5-flash-lite) through a second zero-key Sprites connector. All wrapped in a gloriously tacky ugly-sweater UI with search, filters, stats and dark/light themes.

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
- [x] Chat panel live (typing indicator + streaming reveal); Gemini connector attached 26 Dec 2026, live model answers verified (mode llm:gemini); honest local retrieval fallback remains if no model answers
- [x] Code pushed to GitHub (cezo484), no secrets in repo — https://github.com/cezo484/radarsweater
- [x] X post from @melisim001 tagging @flydotio — https://x.com/melisim001/status/2136758255502164160
- [x] Submission sent by email to customer-success@email.fly.io on 26 Dec 2026 12:41 TSİ (no form on fly.io/hackmas; Gmail id 1a2b1b9cee2a0e8c)
