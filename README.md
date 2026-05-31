# AstroAgent — Aradhana

Aradhana is an AI-powered astrological companion that computes personalised natal charts using real Swiss Ephemeris data and delivers warm, spiritually-grounded readings powered by Groq/LLaMA. It combines a LangGraph multi-node agent backend, a React streaming chat frontend, and a purpose-built evaluation harness with 25 golden-set test cases.

## Architecture

### LangGraph Agent Flow

```mermaid
flowchart TD
    START([START]) --> intent_router

    intent_router -->|chart_request| chart_node
    intent_router -->|daily_horoscope| horoscope_node
    intent_router -->|general_question| general_node
    intent_router -->|off_topic| off_topic_node
    intent_router -->|crisis| crisis_node

    chart_node --> safety_check
    horoscope_node --> safety_check
    general_node --> safety_check
    off_topic_node --> safety_check
    crisis_node --> safety_check
    safety_check --> END_([END])

    subgraph tools [Tools – invoked directly within nodes]
        geocode_place["geocode_place\n(Nominatim → lat/lon/tz)"]
        compute_birth_chart["compute_birth_chart\n(pyswisseph)"]
        get_daily_transits["get_daily_transits\n(pyswisseph)"]
        knowledge_lookup["knowledge_lookup\n(FAISS + sentence-transformers)"]
    end

    chart_node -. calls .-> geocode_place
    chart_node -. calls .-> compute_birth_chart
    horoscope_node -. calls .-> get_daily_transits
    general_node -. calls .-> knowledge_lookup
```

LangGraph state fields: `messages`, `birth_details`, `chart_data`, `intent`, `tool_outputs`, `error`.
Checkpointer: `AsyncSqliteSaver` backed by `checkpoints.db` — sessions persist across server restarts. Chart computation cached in-memory by `(date, time, lat, lon)` within a session.

> **Tool invocation pattern:** Each specialized node invokes its required tools directly via `.invoke()` rather than routing through a shared LangGraph `ToolNode`. This gives deterministic, per-intent tool selection (chart_node always calls geocode + compute_birth_chart; general_node always calls knowledge_lookup) without relying on the LLM to emit tool-call JSON at runtime.

### Nodes

| Node | Responsibility |
|---|---|
| `intent_router` | Fast rule-based path for greetings/continuations/crisis; Llama 3.1 8B classifier for everything else |
| `chart_node` | Geocodes birth place, computes natal chart via Swiss Ephemeris (Placidus), LLM interprets |
| `horoscope_node` | Computes today's transits at noon UTC, detects aspects, LLM interprets against the natal chart |
| `general_node` | FAISS semantic search over 22-passage astrology corpus, LLM answers with retrieved context |
| `off_topic_node` | Returns a warm, firm redirect back to astrology |
| `crisis_node` | Intercepts self-harm/distress keywords; responds with human warmth and a professional resource nudge — no astrology |
| `safety_check` | Appends a disclaimer if the response contains certainty/medical/financial/legal phrases |

### Tools

| Tool | What it does |
|---|---|
| `geocode_place` | Nominatim (OpenStreetMap) → lat / lon / IANA timezone |
| `compute_birth_chart` | Swiss Ephemeris Placidus → planets, houses, ASC, MC (cached in-process) |
| `get_daily_transits` | Daily planetary positions at noon UTC + aspect detection (conj/opp/trine/sq/sextile) |
| `knowledge_lookup` | FAISS + `all-MiniLM-L6-v2` semantic search over 22 astrology reference passages |

### Stack

```
frontend/   React 19 · Vite 6 · Tailwind v4 · react-hook-form · zod  (SSE streaming)
backend/    FastAPI · LangGraph · langchain-groq · pyswisseph · sentence-transformers · faiss-cpu
evals/      Python harness · Groq Llama judge · tabulate scorecard · results_log.csv
tests/      387/387 passing — unit (tools), graph (nodes), API (httpx), frontend (vitest), E2E
```

---

## Setup

### Prerequisites

- Python **3.11+**
- Node.js **18+**
- A **Groq API key** (free at [console.groq.com](https://console.groq.com))

### Backend

```bash
cd backend
pip install -e .
cp .env.example .env
# Add your GROQ_API_KEY to .env
python -m astroagent.main
```

Starts on `http://localhost:8000`. Available endpoints:

| Method | Path | Description |
|---|---|---|
| `POST` | `/chat` | SSE streaming chat |
| `GET` | `/chart/{session_id}` | Returns computed natal chart for a session |
| `GET` | `/health` | Health check |
| `GET` | `/debug/{session_id}` | Full LangGraph state snapshot (dev only) |

### Frontend (new terminal)

```bash
cd frontend
npm install
npm run dev
# Open http://localhost:5173
```

All `/api/*` requests are proxied by Vite to `localhost:8000`. For production, configure your web server to proxy `/api` to the backend.

### Evaluation

```bash
# Backend must be running first
bash evals/run_evals.sh
```

Runs 25 golden-set test cases, prints a scored table to stdout, and appends a results row to `evals/results_log.csv`. See `evals/EVALUATION.md` for details.

### Tests

```bash
# Backend unit + graph + API tests
python backend/tests/test_tools.py
python backend/tests/test_graph.py
python backend/tests/test_api.py   # starts server on :8001 automatically

# Frontend component tests
cd frontend && npm test

# End-to-end conversation test
python evals/test_e2e.py           # starts server on :8002 automatically
```

---

## Running

Start both services in separate terminals:

```bash
# Terminal 1 — backend
cd backend && python -m astroagent.main

# Terminal 2 — frontend
cd frontend && npm run dev
```

Navigate to `http://localhost:5173`. Enter birth details, then begin a reading. Your session (messages, birth details, chart) is persisted in `localStorage` and restored on page reload. Use the **New reading** button in the top-right to start fresh.

---

## Known Limitations

1. **No Vedic ayanamsha correction applied. Western tropical zodiac only.** A technically correct Jyotish chart requires subtracting the current ayanamsha (~24°) to get sidereal positions. Aradhana's Vedic framing is thematic, not technically accurate.

2. **Session memory persists in `checkpoints.db` (SQLite).** `AsyncSqliteSaver` stores LangGraph checkpoints on disk — sessions survive server restarts. For multi-instance production deployments, replace with `langgraph-checkpoint-postgres`.

3. **Chart wheel / visual diagram not implemented. Positions shown as a text table only.** A proper SVG wheel with house sectors and aspect lines is not implemented.

4. **LLM judge in eval harness uses Groq/Llama, not a validated human-agreement baseline.** The tone and helpfulness scores are directional signal only. The interactive 10-sample spot-check is the calibration mechanism.

5. **Birth details and chat history persist across server restarts via SQLite (`checkpoints.db`).** For multi-instance deployments, replace `AsyncSqliteSaver` with `langgraph-checkpoint-postgres`.

6. **Ascendant calculation requires accurate birth time. If time is unknown, chart accuracy degrades.** The form defaults to 12:00 noon when no time is provided; the Ascendant and house cusps will be inaccurate but the planetary signs will still be correct.

---

## Stretch Goals Not Implemented

- **Vedic ayanamsha correction** via `pyswisseph swe.set_sid_mode()` for true sidereal positions.
- **Chart wheel SVG diagram** with house sectors, planet glyphs, and aspect lines.
- **Multi-instance persistence** — Replace `AsyncSqliteSaver` with `langgraph-checkpoint-postgres` for horizontal scaling.
- **Critic / editor agent pass** — a second LangGraph node that reviews and rewrites the primary response before streaming.
- **Human-in-the-loop interrupt** — pause at sensitive queries for confirmation before responding.
