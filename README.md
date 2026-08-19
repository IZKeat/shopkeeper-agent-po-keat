# shopkeeper-agent

> A natural-language-to-SQL agent that lets non-technical users query e-commerce data in plain language — no SQL knowledge required.

## Overview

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

## Highlights

- **Precise retrieval, not a full schema dump.** Instead of handing the LLM the entire warehouse schema, the system first retrieves only the fields, metrics, and values relevant to the question via Qdrant (BGE vector search) and Elasticsearch (IK tokenized phrase match). This removes the root cause of hallucinated field values, and keeps the context from ballooning as the warehouse grows.

- **A self-correcting SQL validation loop.** Generated SQL isn't executed blindly — it's first validated with `EXPLAIN` against the warehouse. If that fails, the specific error message is fed back to the LLM to regenerate the query, so most failures self-heal without the user ever seeing them.

- **Two-stage filtering keeps noise out of SQL generation.** The three parallel recall nodes (column/value/metric) tend to return a broad candidate set. `filter_table` and `filter_metric` have the LLM narrow that set down before generation — in practice, a recall result full of loosely related fields collapses down to just the relevant ones after this step, and SQL accuracy improves noticeably as a result.

- **Node-level progress instead of a black-box spinner.** Every LangGraph node streams its own progress via `stream_writer`, forwarded to the frontend as SSE events (`progress` / `result` / `error`). Users see each step as it happens — recalling fields, generating SQL — rather than waiting on a single opaque request, and even mid-stream failures arrive as a friendly SSE message instead of a raw HTTP error.

## Architecture

The system is two independent paths sharing the same infrastructure: an **offline path** that builds a
searchable metadata knowledge base from the warehouse schema, and an **online path** that answers each
user query by running a LangGraph agent over that knowledge base.

![Shopkeeper Agent architecture](docs/architecture.svg)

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