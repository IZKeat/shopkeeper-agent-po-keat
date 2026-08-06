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
| **11** | **关键词抽取与多路召回** | `11-agent-keyword-multi-recall` | 🔴 **进行中** |
| 12 | 召回合并与上下文构建 | `12-agent-merge-retrievals` | 🔲 |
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

---

## 当前停在哪

**Ch11 · 分支 `11-agent-keyword-multi-recall`** — 关键词抽取 + 三路召回。
交付：`extract_keywords` / `recall_column` / `recall_metric` / `recall_value` 四节点 + State/Context 扩展 + 三个 Repository 的 `search` 方法 + 三份 `.prompt`。
**下一动作：** §3.1 §3.2 — 给 `DataAgentState` 加 4 字段（keywords + 三个 retrieved_*_infos）、给 `DataAgentContext` 加 4 工具字段。未开始。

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

---

## 我的规矩（每章提醒自己）

**四条硬规矩：** ①名字复制粘贴不手打 ②能跑先跑再说、报错逐字读 ③贴原文不转述 ④注释先讲懂再固化（写 why 不写 what、一律英文）
**代码标记：** 🟢 复制粘贴 / 🔴 手写（面试会问"为什么这样设计"）/ 🟡 自己查（dir / help / print）
**检验标准：** 「面试官指着这 20 行让我讲，我讲得出来吗？」讲不出来 = 这段代码等于不存在。
**内省三招：** `dir(obj)` 有哪些方法 / `help(obj.method)` 要哪些参数 / `print(结果)` 返回什么结构。