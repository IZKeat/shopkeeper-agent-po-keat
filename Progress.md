# PROGRESS — shopkeeper-agent (E-commerce NL2SQL Query Agent)

> This file only tracks: **chapter status + where I currently am + deviations from the tutorial**.
> Implementation details aren't recorded here (it's all in the git diff). Learning approach: no cloning — rebuild chapter by chapter by hand; `app/` core logic is hand-written, config files can be copied.

---

## One-line project pitch

A user asks in natural language, e.g. "total sales in North China last month" → the system retrieves relevant columns/metrics/values → an LLM generates SQL step by step → validates and executes it → streams the result back.
Two main threads: Ch7-9 **metadata knowledge base construction** (tables/columns/metrics → MySQL + Qdrant + ES); Ch10-17 **natural-language querying** (LangGraph-orchestrated retrieval → SQL generation/validation/execution → SSE streaming).

---

## Overall progress (18 chapters)

| Ch | Title | Branch | Status |
|---|---|---|---|
| 0 | Preface (project positioning) | - | skimmed |
| 1 | Project overview & data warehouse fundamentals | - | ⏸️ not started |
| 2 | Overall architecture & agent flow | - | ⏸️ not started |
| 3 | Dev environment & base services | `03-env-services` | ✅ |
| 4 | Project structure & config management | `04-structure-config` | ✅ |
| 5 | Qdrant & ES integration | `05-qdrant-es` | ✅ |
| 6 | MySQL, embedding integration & logging | `06-mysql-embedding-log` | ✅ |
| 6.5 | Config/secret separation (.env / secrets) | - | ✅ |
| 7 | Metadata knowledge base overview & build entry point | `07-metadata-base-overview` | ✅ |
| 8 | Syncing tables & columns to the metadata DB | `08-metadata-table-column-sync` | ✅ |
| 9 | Building column & metric retrieval capability | `09-metadata-retrieval-capability` | ✅ |
| 10 | Query agent workflow skeleton | `10-agent-workflow-skeleton` | ✅ |
| 11 | Keyword extraction & multi-path retrieval | `11-agent-keyword-multi-recall` | ✅ |
| 12 | Retrieval merging & context construction | `12-agent-merge-retrievals` | ✅ |
| 13 | Filtering/completion before SQL generation | `13-agent-filter-extra-context` | ✅ |
| 14 | SQL generation & execution loop | `14-agent-sql-loop` | ✅ core of the core |
| 15 | API fundamentals & FastAPI | `15-api-streaming-basics` | ✅ |
| 16 | Query endpoint & dependency wiring | `16-api-query-service` | ✅ |
| 17 | Frontend/backend integration & log tracing | `17-api-integration-logging` | ✅ finish line |

> Ch11-14 is the 🔴 hand-write hot zone (LangGraph nodes / retrieval / SQL loop) — interviewers love asking about this.

---

## 🔴 Deviations from the tutorial (not documented anywhere else — the most valuable part of this file)

Check this before following the tutorial each time, to avoid the same pitfalls:

1. **Both the Qdrant and ES repositories are async** (matches the tutorial): the column/metric `QdrantRepository` uses `AsyncQdrantClient`; `ValueESRepository` uses `AsyncElasticsearch` + `elasticsearch.helpers.async_bulk`. Everything is `async def` + `await` — both sides call `await repository.search()` when writing the `search` method.
2. **ES index name is `value_info_index`** (tutorial uses `value_index`).
3. **ES field aligned with the tutorial's `column_id`** (no longer `table_name`); the mapping adds `"dynamic": False` to prevent unexpected fields from being auto-indexed; `index()` takes a `ValueInfo` entity directly (not a dict).
4. **MySQL pipeline idempotency fixed**: `MetaMysqlRepository`'s 4 `save_*` methods changed from `session.add_all` (plain INSERT) to per-row `await session.merge(model)`; re-running `build()` now overwrites instead of hitting a 1062 primary-key collision — no more manual TRUNCATE needed.
5. **ES idempotency fixed**: `_id` uses `value_info.id` directly (the service layer already assembles it as `f"{column_info.id}.{value}"` when building `ValueInfo`, which is already unique — no need to append `value` again); re-running overwrites instead of accumulating, verified with count=22 across two builds.
6. **Final call on the embedding_client interface: `.feature_extraction()`, not `.aembed_query()`** (the tutorial uses `HuggingFaceEndpointEmbeddings`; this project didn't go that route). `embedding_client_manager.init()` builds a `huggingface_hub.AsyncInferenceClient`; the only embedding interface that actually exists across the whole project is `.feature_extraction(text=...)` (verified in use in chapter 9's `meta_knowledge_service.py`). `recall_column`/`recall_metric` were changed to call it the same way as chapter 9: `(await embedding_client.feature_extraction(text=keyword))[0].tolist()` (verified against the real service: passing a single string as `text` returns a numpy array of shape `(1, 1024)` — take `[0]` for the first row, then convert to a list). The type annotation for `embedding_client` in `context.py` was updated from `HuggingFaceEndpointEmbeddings` to `AsyncInferenceClient` accordingly. **`embedding_client_manager` itself was not changed**, to avoid touching the build pipeline already verified in chapter 9.
7. **All 3 `prompts/*.prompt` files were written from scratch — the tutorial doesn't give the full text**, only the constraint description for the §11.9 value-retrieval one (output value-level content only; column names/table names/metrics/SQL are forbidden; enumerated values/entities/time-semantic words/role-audience tags are allowed). All three follow the same format convention: "the LLM outputs a raw JSON string array, no explanation or markdown code fences" — this is tightly coupled to the `JsonOutputParser` + `keywords + result` (list concatenation) code; if the prompt format is ever not a pure JSON array, this is where it breaks.
8. **The `if __name__ == "__main__": main()` block at the end of `main.py` was just deleted**, not fixed. It's dead code left over from the `uv init` scaffold — the commit in ch17 that added middleware replaced `main()` with the FastAPI app but never cleaned up the call site, which would `NameError` if it ever ran (it never actually runs, since the project is always started with `uv run fastapi dev main.py`). The tutorial's reference `main.py` doesn't have this block either, so it was just removed.
9. **`validate_sql` writes `"error"`, not `"success"`, to `progress.status` when EXPLAIN fails** — the tutorial doesn't specify this detail, it only says this node must not `raise` (it's a business-logic branch handed off to `correct_sql` to fix). But not raising doesn't mean the frontend should see "success" — marking it `error` lets the frontend show this step as failed before `correct_sql` steps in, which is more intuitive than silently reporting success. The judgment still comes from whether `dw_mysql_repository.validate()` raises; the no-raise behavior itself is unchanged.

---

## Where I currently am

**All 18 chapters (Ch0-Ch17) are complete.** The project runs end to end: natural-language question → keyword extraction → three-way retrieval (columns/metrics/values) → merge & completion → filter & compress → add date/DB context → generate SQL → validate/correct → execute → SSE streaming, with the frontend receiving three unified message types — `progress`/`result`/`error` — and concurrent requests traceable end to end in the logs by `request_id`.

Ch17 (frontend/backend integration & log tracing, the tutorial's last chapter) tested live: after starting the backend, ran the real query "total sales in North China" through the full chain end to end and got `{"type": "result", "data": [{"销售总额": 41099.5}]}`; stopped the `mysql` container to verify the error path, confirming the exception correctly turns into `{"type": "error", "message": "..."}` instead of hanging or a 500; verified `request_id` isolation across two concurrent requests — filtering the logs by id shows each request as a clean, complete, non-cross-contaminated node chain.

---

## Completed-chapter quick reference (status only — see git / Drive notes for details)

- **Ch03** Environment: all five containers up; the dw + meta databases auto-created; `Up` ≠ ready — must verify with an actual probe
- **Ch04** Config: 9 dataclasses + a 4-step `load_config()` (structured → load → merge → to_object)
- **Ch05** Clients: Qdrant/ES wired up in `app/clients/`; IK tokenizer (`ik_max_word` for indexing / `ik_smart` for querying); mapping is immutable once set
- **Ch06** MySQL/embedding/logging: `MySQLClientManager`, TEI+bge, loguru+ContextVar; `asyncmy` blocked on Windows → switched to `aiomysql`
- **Ch06.5** Secret separation: add `.env` to `.gitignore` *before* writing any passwords into it; YAML keeps `${oc.env:...}` placeholders
- **Ch07** Metadata entry point: meta_config + build-script skeleton + service skeleton; four roles (config/entities/models/mapper)
- **Ch08** Persisting tables/columns: `_save_tables_to_meta_db`; `get_column_types` batches at the outer level, `get_column_values` at the inner level; the transaction boundary lives in the Service layer
- **Ch09** Retrieval capability: columns → Qdrant (57 points), values → ES (22 docs), metrics → Qdrant+meta; one idempotency principle applied in two places
- **Ch10** Workflow skeleton: `DataAgentState` (query/error) + `DataAgentContext` (placeholder with `pass`) + placeholder nodes + graph assembly; `uv run python -m app.agent.graph` runs the streaming-progress path end to end
- **Ch11** Keyword extraction & multi-path retrieval: `extract_keywords` (jieba) + `recall_column`/`recall_metric` (Qdrant+embedding) + `recall_value` (ES) — all three nodes written and verified end to end; two environment gotchas (empty prompt, wrong embedding interface) resolved, see "Deviations from the tutorial" #6 #7
- **Ch12** Retrieval merging & context construction: `merge_retrieved_info` dedupes and merges the three retrieval paths, groups by `table_id`, backfills each table's primary/foreign key columns (vector retrieval tends to miss semantically weak foreign keys), and assembles `TableInfoState`/`MetricInfoState` for downstream use
- **Ch13** Filtering/completion before SQL generation: `filter_metric`/`filter_table` use an LLM to compress the wide table info merged in ch12 down to the subset relevant to the current question; `add_extra_context` adds the current date/weekday/quarter + DB dialect/version info
- **Ch14** SQL generation & execution loop (the core of the core): `generate_sql` serializes the context to YAML and feeds it to the LLM to generate SQL; `validate_sql` checks syntax via `explain` — success goes to `run_sql`, failure goes to `correct_sql`; `correct_sql` regenerates with the original error message attached; `run_sql` actually executes and gets the result rows
- **Ch15** API fundamentals & FastAPI: built out the `app/api/` skeleton (`query_router`/`query_schema`); `dependencies.py`/`lifespan.py`/`query_service.py` left as empty shells for now
- **Ch16** Query endpoint & dependency wiring: `dependencies.py` assembles the full dependency graph `QueryService` needs (repositories + embedding client + MySQL session); `lifespan.py` adds startup/shutdown for the ES/Qdrant client managers; `query_router.py`/`query_service.py` wire the graph's `astream` into a `StreamingResponse`
- **Ch17** Frontend/backend integration & log tracing: all 12 nodes standardized on the `{"type":"progress","step":...,"status":"running"/"success"/"error"}` protocol + `try/except/raise` (except `validate_sql`, which doesn't raise — see "Deviations from the tutorial" #9); added the `{"type":"result",...}` frame that `run_sql` had been missing all along; `main.py` gained a `request_id` middleware, wired into the existing `ContextVar` + loguru injection. Three end-to-end tests (normal/error/concurrent) are covered above under "Where I currently am"

---

## My rules (a reminder to myself each chapter)

**Four hard rules:** ① copy-paste names, never type them by hand ② run it first and see, read every error message word for word ③ paste the original text, don't paraphrase it ④ understand a comment before you commit to it (write the why, not the what, always in English)
**Code markers:** 🟢 copy-pasted / 🔴 hand-written (interviewers will ask "why did you design it this way") / 🟡 looked up myself (dir / help / print)
**Litmus test:** "If an interviewer pointed at these 20 lines and asked me to explain them, could I?" If not, that code effectively doesn't exist.
**Three introspection moves:** `dir(obj)` — what methods does it have / `help(obj.method)` — what parameters does it need / `print(result)` — what structure does it return.