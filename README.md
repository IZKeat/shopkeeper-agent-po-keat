# shopkeeper-agent

> A natural-language-to-SQL agent that lets non-technical users query e-commerce data in plain language — no SQL knowledge required.

## 📖 Overview

In real-world data-querying scenarios, there's a persistent gap between the people who *have* questions and the data that holds the answers:

- **Business users** rarely write SQL — they know what they want to ask, but not how to ask the database.
- **Data analysts** struggle to keep an entire warehouse in their heads: table structures, relationships, field names, metric definitions, and the actual values a field can take.
- The **communication overhead** between the two — translating a business question into a correct query — costs time and slows everyone down.

The obvious shortcut — handing the entire schema to an LLM and letting it figure things out — breaks down in practice: context management fails at scale, and the model produces SQL with inaccurate field values.

**shopkeeper-agent** closes this gap:

1. Users ask questions in **plain natural language**.
2. The system **automatically recalls** only the fields, metrics, and field-values relevant to the question.
3. The LLM reasons over this **precise, filtered context** instead of the full schema.
4. The LLM **generates SQL** and queries the database.
5. Results stream back to the user via **SSE streaming**.

## 🛠️ Tech Stack

| Module | Technology | Role |
|---|---|---|
| 🏬 Teaching Data Warehouse | `MySQL` | Simulates fact tables, dimension tables, and an analytical query environment |
| 🗂️ Metadata Store | `MySQL` / `SQLAlchemy` | Stores structured metadata — tables, fields, metrics, and field-metric relationships |
| 🔍 Vector Retrieval | `Qdrant` | Stores field and metric vectors, enabling semantic recall |
| 🔎 Full-Text Search | `Elasticsearch` | Stores actual field values, supports keyword and phrase matching (IK tokenizer) |
| 🧬 Embedding | `TEI` / `BAAI/bge-large-en-v1.5` | Converts fields, metrics, and questions into vectors |
| 🕸️ Agent Orchestration | `LangGraph` | Orchestrates the multi-stage query workflow |
| 🔌 Model Integration | `LangChain` / `Gemini` | Wraps LLM and embedding calls |
| 🚀 Backend API | `FastAPI` | Provides the query API, dependency injection, and lifecycle management |
| 📡 Streaming Protocol | `SSE` | Streams node progress, query results, and error messages in real time |
| 💻 Frontend | `React` / `Vite` / `Tailwind CSS` | Chat-style query interface with flow visualization |
| 🪵 Logging & Tracing | `ContextVar` / `loguru` | Injects `request_id` into concurrent requests, easing traceability |
| 📦 Dependency Management | `uv` / `pnpm` | Manages Python backend and frontend dependencies |

## ✨ Highlights

- **Precise retrieval, not a full schema dump.** Instead of handing the LLM the entire warehouse schema, the system first retrieves only the fields, metrics, and values relevant to the question via Qdrant (BGE vector search) and Elasticsearch (IK tokenized phrase match). This removes the root cause of hallucinated field values, and keeps the context from ballooning as the warehouse grows.

- **A self-correcting SQL validation loop.** Generated SQL isn't executed blindly — it's first validated with `EXPLAIN` against the warehouse. If that fails, the specific error message is fed back to the LLM to regenerate the query, so most failures self-heal without the user ever seeing them.

- **Two-stage filtering keeps noise out of SQL generation.** The three parallel recall nodes (column/value/metric) tend to return a broad candidate set. `filter_table` and `filter_metric` have the LLM narrow that set down before generation — in practice, a recall result full of loosely related fields collapses down to just the relevant ones after this step, and SQL accuracy improves noticeably as a result.

- **Node-level progress instead of a black-box spinner.** Every LangGraph node streams its own progress via `stream_writer`, forwarded to the frontend as SSE events (`progress` / `result` / `error`). Users see each step as it happens — recalling fields, generating SQL — rather than waiting on a single opaque request, and even mid-stream failures arrive as a friendly SSE message instead of a raw HTTP error.

## 🏗️ Architecture

The system is two independent paths sharing the same infrastructure: an **offline path** that builds a
searchable metadata knowledge base from the warehouse schema, and an **online path** that answers each
user query by running a LangGraph agent over that knowledge base.

[![Shopkeeper Agent architecture](docs/architecture.svg)](docs/architecture.svg)

*(the diagram is dense — click it to open the full-resolution SVG in a new tab)*

**Offline — metadata knowledge base build.** `build_meta_knowledge.py` reads the warehouse's table
structure and sample values, then writes into three stores per `meta_config.yaml`: field/table/metric
definitions go to Meta MySQL, column and metric embeddings go to Qdrant (via a TEI server running
`bge-large-en-v1.5`), and indexable field values go to Elasticsearch with an IK tokenizer. This runs once
(or on schema changes), not per request.

**Online — the LangGraph query pipeline.** A request comes in through `query_router.py`, and FastAPI's
`dependencies.py` recursively assembles the per-request `QueryService` — a client singleton (Qdrant,
Elasticsearch, embedding) is reused across requests, while a MySQL session is opened fresh per request.
`QueryService` then drives a LangGraph graph (`graph.astream`) through:

1. `extract_keywords` — spaCy NER and noun-chunk extraction on the raw query.
2. Three parallel recall nodes — `recall_column`, `recall_value`, `recall_metric`. All three first call the
   LLM to expand the extracted keywords, then search Qdrant (BGE embeddings) or Elasticsearch (IK phrase
   match) — the LLM isn't only used for the final SQL generation, it's part of every recall step.
3. `merge_retrieved_info` — merges the three recall results and backfills primary/foreign-key columns from
   Meta MySQL that vector search alone tends to miss (a bare `region_id` rarely has query-relevant
   semantics, but `generate_sql` needs it to build joins).
4. `filter_table` / `filter_metric` — the LLM narrows the merged candidates down to what's actually
   relevant to the question.
5. `add_extra_context` — adds the current date and the warehouse's SQL dialect, so the model can resolve
   relative expressions like "this month" or "last 7 days".
6. `generate_sql` — prompts the LLM for a candidate query.
7. `validate_sql` — runs `EXPLAIN` against the warehouse. If it fails, `correct_sql` retries the LLM with
   the specific error message before `run_sql` executes; if it passes, `run_sql` executes directly.

Every node streams its own progress out through `stream_writer`, which `QueryService` forwards to the
frontend as SSE events (`progress` / `result` / `error`) — including mid-stream errors, which are wrapped
as an `error`-typed SSE message rather than an HTTP error status, since the response's headers are already
committed once streaming starts.

**Infrastructure.** MySQL, Elasticsearch (+Kibana), Qdrant, and the TEI embedding server all run via
`docker/docker-compose.yaml`. The backend is managed with `uv` (Python), the frontend with `pnpm`.

## 🎯 Key Design Decisions

This section records the *why* behind the choices above — the context that forced each decision,
the alternatives considered, and the trade-offs accepted. For *what* the system does, see
[Architecture](#-architecture); this section only covers *why* it was built that way.

### KDD-1: Precise retrieval instead of dumping the full schema to the LLM

**Context.** The naive approach — hand the LLM the entire warehouse schema and let it pick what
it needs — was the first thing considered.

**Decision.** Retrieve only the fields, metrics, and values relevant to the question (via Qdrant
+ Elasticsearch) and give the LLM that filtered subset instead of the full schema.

**Alternatives considered.** Full-schema-in-context: rejected because as the warehouse grows, the
context balloons, the model's attention dilutes across irrelevant tables, and it starts
hallucinating field names/values or drifting off the actual question.

**Consequences.** Query accuracy no longer degrades as the warehouse grows, at the cost of needing
a retrieval layer (Qdrant/ES) and an offline indexing step (see KDD-5) that a full-schema approach
wouldn't require.

### KDD-2: EXPLAIN validation before real execution

**Context.** Generated SQL can be syntactically invalid or reference retrieved-but-irrelevant
fields. Running it directly against the warehouse risks wasted execution cost on queries that
were never going to succeed.

**Decision.** Before `run_sql` executes anything, `validate_sql` runs `EXPLAIN <sql>` against the
warehouse as a cheap parse/plan check. If `EXPLAIN` fails, `correct_sql` re-prompts the LLM with
the specific error message; the corrected SQL then goes to `run_sql` directly.

**Alternatives considered.** Executing the generated SQL directly and handling failures
after-the-fact: rejected because it's more expensive to fail late, and a raw DB error is a worse
signal to feed back to the LLM than a targeted `EXPLAIN` error.

**Consequences.** Most syntactic/reference errors self-heal before they reach real execution.

**Known limitation.** This is a *single-shot* correction, not a retry loop: `correct_sql`'s output
goes straight to `run_sql` (`app/agent/graph.py`) without a second `EXPLAIN` pass. If the LLM's
corrected SQL is still broken, `run_sql` just fails — there is currently no bounded retry loop
between `correct_sql` and `validate_sql`. Worth revisiting if single-shot correction proves
insufficient in practice.

### KDD-3: Two-stage filtering after broad parallel recall

**Context.** The three parallel recall nodes are intentionally broad — they're designed to catch
anything even loosely relevant, so nothing relevant gets missed. That breadth is itself a problem:
loose relevance means a lot of noise reaches `merge_retrieved_info`.

**Decision.** After merging recall results into candidate tables/columns/metrics, `filter_table`
and `filter_metric` each make a dedicated LLM call to narrow the merged set down to what's
actually relevant to the question, before `generate_sql` ever sees it.

**Alternatives considered.** Feeding the merged (unfiltered) candidate set straight into
`generate_sql`: rejected — noisy context degrades SQL accuracy the same way a full schema dump
does (see KDD-1), just at a smaller scale.

**Consequences.** One extra LLM round-trip per query, in exchange for measurably cleaner
generation context.

### KDD-4: Node-level SSE progress instead of a single response

**Context.** The query pipeline has multiple LLM calls and DB round-trips, so a single blocking
request can take a noticeable amount of time with no feedback.

**Decision.** Every LangGraph node emits its own progress via `stream_writer`, forwarded to the
frontend as SSE events (`progress`/`result`/`error`), including errors that occur mid-stream after
headers are already committed.

**Alternatives considered.** Waiting for the full graph to finish and returning one response:
rejected on two fronts — debugging (a black-box failure doesn't tell you which node failed) and UX
(a long silent wait reads as the system being stuck, not working).

**Consequences.** Failures are traceable to a specific node, and users see incremental progress
instead of a spinner — at the cost of a slightly more complex streaming response contract on both
backend and frontend.

### KDD-5: Offline metadata build separated from the online query path

**Context.** The warehouse's table structure, field/metric definitions, and sample values change
rarely — schema changes are the exception, not the norm — while every query needs to search
against that metadata.

**Decision.** `build_meta_knowledge.py` is a standalone script that builds the metadata store
(MySQL + Qdrant + Elasticsearch) once, run manually on setup or schema change. The online path
(`QueryService`) only ever reads from these stores — it never invokes the build logic.

**Alternatives considered.** Computing/refreshing metadata on each request: rejected as pure waste
— the data doesn't change per-request, so recomputing it per-request burns both time and
resources for no benefit.

**Consequences.** Query latency isn't paying for metadata computation, but the metadata store can
go stale if a schema change happens and the script isn't rerun — that's an operational step someone
has to remember, not something the system enforces.

### KDD-6: Three separate recall nodes instead of one unified recall

**Context.** Columns, values, and metrics aren't the same kind of thing to search for, and they
don't need the same retrieval strategy.

**Decision.** Keep `recall_column`, `recall_value`, and `recall_metric` as three independent
parallel nodes, each with the retrieval strategy suited to what it's searching (see KDD-7).

**Alternatives considered.** One unified recall node handling all three: rejected because column,
value, and metric queries connect to different stores and use fundamentally different matching
logic — bundling them would mean shoehorning a single interface over mismatched requirements
instead of letting each one specialize.

**Consequences.** Three nodes to maintain instead of one, but each is simple and specialized;
running them in parallel also keeps total recall latency down to the slowest of the three rather
than their sum.

### KDD-7: Elasticsearch exact/phrase match for values, Qdrant vector similarity for columns/metrics

**Context.** Values, columns, and metrics have opposite correctness requirements. A value
(e.g. a region name) must match the *actual* data in the warehouse exactly — a near-miss value is
a wrong value, and using it produces SQL that returns zero rows or errors outright. A column or
metric name, on the other hand, is something the user will describe in their own words, never the
exact internal identifier — so the system has to *infer* which column/metric they most likely
meant.

**Decision.** `recall_value` queries Elasticsearch with `match_phrase` (near-exact, ordered-term
matching) against real warehouse values. `recall_column`/`recall_metric` embed the query and run
Qdrant cosine-similarity search against column/metric name embeddings.

**Alternatives considered.** Vector similarity for values: rejected — approximate matching on
values that must be literally correct risks retrieving a value that doesn't actually exist in the
warehouse, which is worse than not finding one at all. Exact/keyword match for columns/metrics:
rejected — users never phrase things using the literal internal field name, so exact matching
would miss almost everything.

**Consequences.** Two different retrieval mechanisms to operate (Qdrant + ES), but each is matched
to what it's actually being asked to guarantee.

### KDD-8: Singleton clients for Qdrant/ES/embedding/MySQL engine, per-request MySQL session

**Context.** Qdrant, Elasticsearch, the embedding client, and MySQL all need a live connection to
be usable, but re-establishing a connection per request would be wasteful, and forgetting to close
one leaks resources.

**Decision.** Qdrant client, Elasticsearch client, embedding client, and the MySQL engine are all
initialized once at FastAPI startup (`lifespan.py`) and reused across every request. MySQL is the
one exception with an extra layer: `dependencies.py` yields a fresh `AsyncSession` per request,
closed when the request ends — but that session is drawn from the same singleton engine's
connection pool, not a freshly opened raw connection.

**Alternatives considered.** Opening a new client/connection per request for all four resources:
rejected — same waste-and-leak risk as above, multiplied by every concurrent request. Sharing one
`AsyncSession` across requests (fully symmetric with Qdrant/ES/embedding): rejected — a SQLAlchemy
session carries transaction and identity-map state that isn't safe to share across concurrent
requests, unlike the effectively stateless Qdrant/ES/embedding clients.

**Consequences.** All four resources get the connection-reuse benefit of a singleton; MySQL usage
carries one extra per-request object (the session) as the cost of using an ORM session safely
under concurrency.

## 📁 Project Structure

```
shopkeeper-agent/
├── app/
│   ├── agent/          # LangGraph graph, state, context, and node implementations
│   ├── api/             # FastAPI routers, dependency injection, lifespan, request schemas
│   ├── clients/          # MySQL, Qdrant, Elasticsearch, embedding client managers
│   ├── conf/              # Config dataclasses, config loader, app_config.yaml, meta_config.yaml
│   ├── core/               # Logging, request_id context, and other cross-cutting utilities
│   ├── entities/            # Business-facing data objects
│   ├── prompt/               # Prompt loading utility
│   ├── repositories/          # MySQL, Qdrant, Elasticsearch data access layer (incl. SQLAlchemy ORM models)
│   ├── scripts/                 # Metadata knowledge base build script
│   └── services/                 # Metadata build service and query service
├── docker/              # Docker Compose, MySQL init SQL, ES plugins, embedding model mount dirs
├── frontend/            # React + Vite + Tailwind CSS frontend project
├── prompts/             # Prompt templates for SQL generation, correction, filtering, etc.
├── main.py              # FastAPI application entrypoint
└── pyproject.toml       # Python project dependencies and tool configuration
```

## 🚀 Getting Started

The repo ships with everything needed for a local dev environment. Follow these steps in order.

### 1. Prerequisites

- Python >= 3.14
- uv
- Docker & Docker Compose
- Node.js & pnpm

### 2. Clone the repo

```bash
git clone https://github.com/IZKeat/shopkeeper-agent.git
cd shopkeeper-agent
```

### 3. Install backend dependencies

```bash
uv sync
```

### 4. Configure the LLM API key

```bash
cp .env.example .env
```

Fill in `.env` with your real credentials:

```
LLM_API_KEY=your_real_api_key
DB_PASSWORD=your_real_db_password
```

`DB_PASSWORD` must match `MYSQL_PASSWORD` in `docker/docker-compose.yaml` (default: `dili123`).

The default config (`app/conf/app_config.yaml`) calls Gemini through an OpenAI-compatible endpoint:

```yaml
llm:
  model_name: gemini-3.5-flash-lite
  api_key: ${oc.env:LLM_API_KEY}
  base_url: "https://generativelanguage.googleapis.com/v1beta/openai/"
```

To use a different OpenAI-API-compatible provider, edit `model_name` and `base_url` in
`app/conf/app_config.yaml`.

### 5. Prepare the embedding model

The project loads `BAAI/bge-large-en-v1.5` through TEI. The model files are too large to commit,
so download them into the Docker mount directory first:

```bash
uv run hf download BAAI/bge-large-en-v1.5 --local-dir docker/embedding/bge-large-en-v1.5
```

If downloading manually, extract the files to `docker/embedding/bge-large-en-v1.5`.

### 6. Start the Docker infrastructure

```bash
docker compose -f docker/docker-compose.yaml up -d
```

Default ports:

| Service | Port |
|---|---|
| MySQL | 3306 |
| Elasticsearch | 9200 |
| Kibana | 5601 |
| Qdrant | 6333 |
| Embedding | 8081 |

`docker/mysql/meta.sql` and `docker/mysql/dw.sql` auto-initialize the metadata store and the
teaching warehouse the first time the MySQL container starts.

### 7. Build the metadata knowledge base

```bash
uv run python -m app.scripts.build_meta_knowledge
```

This writes table/field metadata to MySQL, field and metric embeddings to Qdrant, and real field
values to Elasticsearch.

### 8. Start the backend

```bash
uv run fastapi dev main.py
```

API:

```
POST http://127.0.0.1:8000/api/query
```

Example request:

```json
{
  "query": "Summarize total sales in the North China region"
}
```

SSE message types:

| Type | Meaning |
|---|---|
| `progress` | Node execution progress |
| `result` | Final query result |
| `error` | Global error message |

### 9. Start the frontend

```bash
cd frontend
pnpm install
pnpm dev
```

By default, Vite proxies `/api` to `http://127.0.0.1:8000`. To change it:

```bash
cd frontend
cp .env.example .env
```

```
VITE_DEV_PROXY_TARGET=http://127.0.0.1:8000
```

## 🚧 Scope

This project focuses on the query-answering pipeline itself, not production governance concerns.
Deliberately out of scope for now:

- User login, role-based permissions, and row/column-level data permission control
- Multi-tenant isolation
- SQL security audit and an execution whitelist
- Query result caching, rate limiting, and performance governance
- A systematic evaluation dataset and automated regression testing
- Monitoring/alerting, distributed tracing, and canary/gray releases
- Multi-turn query memory, follow-up query rewriting, and conversation/session management —
  every request is currently stateless, with no session or history concept

These are natural next steps once the core pipeline is solid, not gaps the current design is
trying to hide.