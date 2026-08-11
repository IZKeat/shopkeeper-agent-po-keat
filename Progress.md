# PROGRESS — shopkeeper-agent（电商问数 NL2SQL Agent）

> 本文件只记：**章节状态 + 当前停在哪 + 偏离教程处**。
> 做了什么细节不写（git diff 里全有）。学习方式：不 clone，逐章手写重建，`app/` 核心逻辑手写、配置文件可抄。

---

## 一句话项目定位

用户用自然语言问「上个月华北地区销售总额」→ 系统召回相关字段/指标/取值 → LLM 分步生成 SQL → 校验执行 → 流式返回结果。
两条主线：Ch7–9 **元数据知识库构建**（表/字段/指标 → MySQL + Qdrant + ES）；Ch10–17 **自然语言问数**（LangGraph 编排召回 → SQL 生成校验执行 → SSE 流式返回）。

---

## 总进度（18 章）

| 章 | 标题 | 分支 | 状态 |
|---|---|---|---|
| 0 | 前言（项目定位） | - | 略读 |
| 1 | 项目概述与数仓基础 | - | ⏸️ 未做 |
| 2 | 整体架构与智能体流程 | - | ⏸️ 未做 |
| 3 | 开发环境与基础服务 | `03-env-services` | ✅ |
| 4 | 项目结构与配置管理 | `04-structure-config` | ✅ |
| 5 | Qdrant 与 ES 接入 | `05-qdrant-es` | ✅ |
| 6 | MySQL、Embedding 接入与日志 | `06-mysql-embedding-log` | ✅ |
| 6.5 | 配置密钥分离（.env / secrets） | - | ✅ |
| 7 | 元数据知识库总览与构建入口 | `07-metadata-base-overview` | ✅ |
| 8 | 表与字段同步到元数据库 | `08-metadata-table-column-sync` | ✅ |
| 9 | 字段与指标检索能力构建 | `09-metadata-retrieval-capability` | ✅ |
| 10 | 问数智能体工作流骨架 | `10-agent-workflow-skeleton` | ✅ |
| 11 | 关键词抽取与多路召回 | `11-agent-keyword-multi-recall` | ✅ |
| 12 | 召回合并与上下文构建 | `12-agent-merge-retrievals` | ✅ |
| 13 | SQL 生成前的过滤补全 | `13-agent-filter-extra-context` | ✅ |
| 14 | SQL 生成与执行闭环 | `14-agent-sql-loop` | ✅ 核心中的核心 |
| 15 | API 基础与 FastAPI | `15-api-streaming-basics` | ✅ |
| 16 | 查询接口与依赖组装 | `16-api-query-service` | ✅ |
| 17 | 前后端联调与日志追踪 | `17-api-integration-logging` | ✅ 终点 |

> Ch11–14 是 🔴 手写重灾区（LangGraph 节点/召回/SQL 循环），面试最爱问。

---

## 🔴 偏离教程处（教程查不到，只有这里记得——本文件最值钱的部分）

每次照教程做前，先看这里，避免踩：

1. **Qdrant + ES repository 均已改成异步**（跟教程一致）：column/metric 的 QdrantRepository 用 `AsyncQdrantClient`；`ValueESRepository` 改用 `AsyncElasticsearch` + `elasticsearch.helpers.async_bulk`。全部 `async def` + `await`，写 `search` 方法时两边都走 `await repository.search()`。
2. **ES 索引名 `value_info_index`**（教程 `value_index`）。
3. **ES 字段已对齐教程用 `column_id`**（不再是 `table_name`），mapping 加了 `"dynamic": False` 防止意外字段被自动建索引，`index()` 直接吃 `ValueInfo` 实体（不是 dict）。
4. **MySQL 链路幂等已修**：`MetaMysqlRepository` 的 4 个 `save_*` 方法从 `session.add_all`（plain INSERT）改成逐条 `await session.merge(model)`，重跑 `build()` 会覆盖而不是撞主键 1062，不用再手动 TRUNCATE。
5. **ES 幂等已修**：`_id` 直接用 `value_info.id`（service 层组装 `ValueInfo` 时已经是 `f"{column_info.id}.{value}"`，本身就唯一，不用再拼一次 value），重跑覆盖不累加，两次 build 都 count=22 验过。
6. **embedding_client 接口最终定案：`.feature_extraction()`，不是 `.aembed_query()`**（教程用的是 `HuggingFaceEndpointEmbeddings`，本项目没走这条路）。`embedding_client_manager.init()` 造的是 `huggingface_hub.AsyncInferenceClient`，全项目唯一真实存在的 embedding 接口就是 `.feature_extraction(text=...)`（chapter 9 `meta_knowledge_service.py` 已验证在用）。`recall_column`/`recall_metric` 改成跟 chapter 9 同一套调用方式：`(await embedding_client.feature_extraction(text=keyword))[0].tolist()`（真机探测过：单条 text 传字符串，返回 shape `(1, 1024)` 的 numpy array，要 `[0]` 取第一行再转 list）。`context.py` 里 `embedding_client` 的类型标注同步从 `HuggingFaceEndpointEmbeddings` 改成 `AsyncInferenceClient`。**没有改 `embedding_client_manager`**，避免动到 chapter 9 已经验证过的构建链路。
7. **`prompts/*.prompt` 三份内容是自己写的，教程没给全文**，只给了 §11.9 值召回那份的约束描述（只输出取值层面内容、禁止字段名表名指标 SQL、可以输出枚举值/实体/时间语义词/角色人群标签）。三份统一走「LLM 直接输出 JSON 字符串数组，不要任何解释或 markdown 代码块」的格式约定，跟 `JsonOutputParser` + `keywords + result`（list 拼接）的代码强绑定——prompt 格式一旦不是纯 JSON 数组就会在这里炸。
8. **`main.py` 结尾那段 `if __name__ == "__main__": main()` 直接删掉了**，不是修好它。这是 `uv init` 脚手架留下的死代码，ch17 加 middleware 那次提交把 `main()` 换成了 FastAPI app 但没清理调用处，执行到会 `NameError`（实际没被执行到，因为项目一直用 `uv run fastapi dev main.py` 启动）。教程给的参考 `main.py` 本来就没有这段，所以直接删。
9. **`validate_sql` 的 `progress.status` 在 EXPLAIN 失败时写的是 `"error"`，不是 `"success"`**——教程原文没规定这个细节，只说了这个节点不能 `raise`（业务分支，交给 `correct_sql` 修）。但节点不 raise 不代表前端就该看到"成功"，标 `error` 能让前端在 `correct_sql` 介入前先把这一步显示为失败，比默默报 success 更符合直觉。判断依据仍然是 `dw_mysql_repository.validate()` 抛不抛异常，不 raise 这个行为本身没变。

---

## 当前停在哪

**全部 18 章（Ch0–Ch17）已完成。** 项目端到端跑通：自然语言问题 → 关键词抽取 → 三路召回（字段/指标/取值）→ 合并补全 → 过滤压缩 → 补充日期/db 上下文 → 生成 SQL → 校验/校正 → 执行 → SSE 流式返回，前端能拿到统一的 `progress`/`result`/`error` 三类消息，并发请求可按 `request_id` 在日志里串起完整链路。

Ch17（前后端联调与日志追踪，教程最后一章）实测：起后端后用真实查询「统计华北地区的销售总额」跑通全链路，拿到 `{"type": "result", "data": [{"销售总额": 41099.5}]}`；把 `mysql` 容器停掉验证过报错路径，确认异常会正确变成 `{"type": "error", "message": "..."}` 而不是卡死或 500；两个并发请求验证过 `request_id` 隔离，日志按 id 过滤后每个请求都是干净的完整节点链路，无交叉污染。

---

## 已通过章节速览（只留状态，细节见 git / Drive 笔记）

- **Ch03** 环境：五容器起、dw+meta 双库自动建成、`Up`≠就绪要实戳验证
- **Ch04** 配置：9 dataclass + `load_config()` 四步（structured→load→merge→to_object）
- **Ch05** 客户端：Qdrant/ES 接入 `app/clients/`，IK 分词（写 ik_max_word / 查 ik_smart）、mapping 不可改
- **Ch06** MySQL/Embedding/日志：`MySQLClientManager`、TEI+bge、loguru+ContextVar；`asyncmy` 被 Win 拦→换 `aiomysql`
- **Ch06.5** 密钥分离：`.env` 先进 `.gitignore` 再写密码；YAML 留 `${oc.env:...}`
- **Ch07** 元数据入口：meta_config + build 脚本骨架 + service 骨架；四角色（配置/entities/models/mapper）
- **Ch08** 表字段入库：`_save_tables_to_meta_db`；`get_column_types` 外层批量、`get_column_values` 内层；事务边界在 Service
- **Ch09** 检索能力：字段→Qdrant(57 point)、取值→ES(22 doc)、指标→Qdrant+meta；幂等一套原理两处落地
- **Ch10** 工作流骨架：`DataAgentState`(query/error) + `DataAgentContext`(pass 占位) + 节点占位 + graph 组装，`uv run python -m app.agent.graph` 流式进度跑通
- **Ch11** 关键词抽取与多路召回：`extract_keywords`(jieba) + `recall_column`/`recall_metric`(Qdrant+embedding) + `recall_value`(ES) 三节点全部写完并端到端验证过；两个环境坑（空 prompt、embedding 接口不对）已解决，详见「偏离教程处」#6 #7
- **Ch12** 召回合并与上下文构建：`merge_retrieved_info` 把三路召回结果去重合并，按 `table_id` 分组，回填每张表的主外键字段（向量召回容易漏掉语义不强的外键），组装成 `TableInfoState`/`MetricInfoState` 给下游用
- **Ch13** SQL 生成前的过滤补全：`filter_metric`/`filter_table` 用 LLM 把 ch12 合并出的宽表信息压缩到跟本次问题相关的子集；`add_extra_context` 补充当前日期/星期/季度 + 数据库方言/版本信息
- **Ch14** SQL 生成与执行闭环（核心中的核心）：`generate_sql` 用 YAML 序列化上下文喂给 LLM 生成 SQL；`validate_sql` 用 `explain` 校验语法，成功走 `run_sql`、失败走 `correct_sql`；`correct_sql` 带着原始错误信息回炉重新生成；`run_sql` 真正执行并拿到结果行
- **Ch15** API 基础与 FastAPI：搭出 `app/api/` 骨架（`query_router`/`query_schema`），`dependencies.py`/`lifespan.py`/`query_service.py` 先留空壳
- **Ch16** 查询接口与依赖组装：`dependencies.py` 组装出 `QueryService` 需要的完整依赖图（各 repository + embedding client + MySQL session）；`lifespan.py` 补上 ES/Qdrant 两个 client manager 的启停；`query_router.py`/`query_service.py` 把 graph 的 `astream` 接到 `StreamingResponse`
- **Ch17** 前后端联调与日志追踪：12 个节点统一改成 `{"type":"progress","step":...,"status":"running"/"success"/"error"}` 协议 + `try/except/raise`（`validate_sql` 例外，不 raise，见「偏离教程处」#9）；补上 `run_sql` 一直缺失的 `{"type":"result",...}` 帧；`main.py` 加 `request_id` middleware，串联已有的 `ContextVar` + loguru 注入。三项端到端实测（正常/报错/并发）见上方「当前停在哪」

---

## 我的规矩（每章提醒自己）

**四条硬规矩：** ①名字复制粘贴不手打 ②能跑先跑再说、报错逐字读 ③贴原文不转述 ④注释先讲懂再固化（写 why 不写 what、一律英文）
**代码标记：** 🟢 复制粘贴 / 🔴 手写（面试会问"为什么这样设计"）/ 🟡 自己查（dir / help / print）
**检验标准：** 「面试官指着这 20 行让我讲，我讲得出来吗？」讲不出来 = 这段代码等于不存在。
**内省三招：** `dir(obj)` 有哪些方法 / `help(obj.method)` 要哪些参数 / `print(结果)` 返回什么结构。