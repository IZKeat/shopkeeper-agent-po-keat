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
| **12** | **召回合并与上下文构建** | `12-agent-merge-retrievals` | 🔲 **下一章** |
| 13 | SQL 生成前的过滤补全 | `13-agent-filter-extra-context` | 🔲 |
| 14 | SQL 生成与执行闭环 | `14-agent-sql-loop` | 🔲 核心中的核心 |
| 15 | API 基础与 FastAPI | `15-api-streaming-basics` | 🔲 |
| 16 | 查询接口与依赖组装 | `16-api-query-service` | 🔲 |
| 17 | 前后端联调与日志追踪 | `17-api-integration-logging` | 🔲 终点 |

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

---

## 当前停在哪

**Ch12 · 分支待开（还在 `11-agent-keyword-multi-recall` 上）** — Chapter 11（关键词抽取 + 三路召回）已跑通验证，下一步是 Ch12 召回合并与上下文构建，节点是 `merge_retrieved_info`（目前还是 ch10 留下的占位实现，只 `sleep(0.5)` 不做事）。

**Ch11 收尾（§11.7 两个坑已解决，§11.9 端到端验证已跑过）：**
- 两个坑修法见上面「偏离教程处」#6 #7（embedding 接口改用 `.feature_extraction()` + 三份 prompt 内容自己写的 JSON 数组格式）
- `graph.py` 的 `__main__` 测试入口按教程思路重写，但字段名/客户端构造方式改成跟本项目实际代码对齐（`column_repo`/`metric_repo`/`value_repo` 而不是教程的 `column_qdrant_repository` 等；用 `create_qdrant_client`/`create_es_client`/`embedding_client_manager` 而不是教程写的 manager 名）
- 实测命令：`uv run python -m app.agent.graph`，query="统计华北地区的销售总额"，全链路（含 ch12+ 占位节点）无报错跑完。抽取关键词 → 三路召回 writer 消息都出现；字段取值召回命中 `dim_region.region_name.华北`；字段召回命中 4 个地区相关字段（`region_name`/`region_id`/`province`/`fact_order.region_id`，没命中 `order_amount`，教程原文也说明"召回不全是正常的，交给后面过滤压缩"）；指标召回命中 `GMV`（教程示例还多命中一个 `AOV`，同理正常）
- 顺手发现一个不影响功能的小噪音：`recall_column`/`recall_metric`/`recall_value` 三个节点的 `writer(...)` 提示文案中英文混用、风格不统一（"recall column message" / "Recalling metric info" / "Recalling column values"），之后有空可以统一成一种语言

**已完成的三个节点（结构回顾）：**
- `extract_keywords`：jieba 分词 + `allowPOS` 过滤 + 原句兜底去重
- `recall_column`：LCEL chain 扩展关键词 → 逐关键词转 embedding → Qdrant 相似度检索 → 按字段 id 去重
- `recall_metric`：跟 `recall_column` 同一套骨架，查 `MetricQdrantRepository`
- `recall_value`：字段取值走 ES 不走 Qdrant，查 `ValueESRepository`，不需要 embedding_client

**下一动作：**
- 开 Ch12 —— 把 `retrieved_column_infos`/`retrieved_metric_infos`/`retrieved_value_infos` 三路结果合并成更适合 SQL 生成用的结构化上下文，实现 `merge_retrieved_info` 节点
- Chapter 11 已经跑通，可以考虑先把 `11-agent-keyword-multi-recall` 合并到 main，再从 main 切 `12-agent-merge-retrievals`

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

---

## 我的规矩（每章提醒自己）

**四条硬规矩：** ①名字复制粘贴不手打 ②能跑先跑再说、报错逐字读 ③贴原文不转述 ④注释先讲懂再固化（写 why 不写 what、一律英文）
**代码标记：** 🟢 复制粘贴 / 🔴 手写（面试会问"为什么这样设计"）/ 🟡 自己查（dir / help / print）
**检验标准：** 「面试官指着这 20 行让我讲，我讲得出来吗？」讲不出来 = 这段代码等于不存在。
**内省三招：** `dir(obj)` 有哪些方法 / `help(obj.method)` 要哪些参数 / `print(结果)` 返回什么结构。