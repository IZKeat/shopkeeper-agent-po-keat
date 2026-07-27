# PROGRESS — shopkeeper-agent（电商问数 NL2SQL Agent）

> 本文件只做**记录 + 规划**。重点在项目本身。
> 学习方式：不 clone 整仓，逐章手写重建。`app/` 核心逻辑手写，配置文件可抄。

---

## 一句话项目定位

用户用自然语言问「上个月华北地区销售总额」→ 系统召回相关字段/指标/取值 → LLM 分步生成 SQL → 校验执行 → 流式返回结果。
学的不是单个框架 API，而是一条 AI 应用完整主线：数据准备 → 检索增强 → 智能体编排 → 接口交付 → 前端联调。

**两条主线：**
- 主线一（Ch7–9）**元数据知识库构建**：表/字段/指标 → MySQL + Qdrant + ES
- 主线二（Ch10–17）**自然语言问数**：LangGraph 编排召回 → SQL 生成校验执行 → SSE 流式返回

---

## 总进度（18 章）

| 章 | 标题 | 分支 | 状态 |
|---|---|---|---|
| 0 | 前言（项目定位） | - | 略读 |
| 1 | 项目概述与数仓基础 | - | ⬜ |
| 2 | 整体架构与智能体流程 | - | ⬜ |
| 3 | 开发环境与基础服务 | `03-env-services` | ✅ 通过 |
| 4 | 项目结构与配置管理 | `04-structure-config` | ✅ 通过 |
| 5 | Qdrant 与 ES 接入 | `05-qdrant-es` | ✅ 通过 |
| 6 | MySQL、Embedding 接入与日志 | `06-mysql-embedding-log` | ✅ 通过 |
| 6.5 | 配置密钥分离（.env / secrets） | - | ✅ 通过 |
| 7 | 元数据知识库总览与构建入口 | `07-metadata-base-overview` | ✅ 通过 |
| 8 | 表与字段同步到元数据库 | `08-metadata-table-column-sync` | ✅ 通过 |
| 9 | 字段与指标检索能力构建 | `09-metadata-retrieval-capability` | ⬜ **下一章** 🔴 Qdrant 向量索引 |
| 10 | 问数智能体工作流骨架 | `10-agent-workflow-skeleton` | ⬜ 🔴 LangGraph 核心 |
| 11 | 关键词抽取与多路召回 | `11-agent-keyword-multi-recall` | ⬜ 🔴 |
| 12 | 召回合并与上下文构建 | `12-agent-merge-retrievals` | ⬜ 🔴 |
| 13 | SQL 生成前的过滤补全 | `13-agent-filter-extra-context` | ⬜ 🔴 |
| 14 | SQL 生成与执行闭环 | `14-agent-sql-loop` | ⬜ 🔴 核心中的核心 |
| 15 | API 基础与 FastAPI | `15-api-streaming-basics` | ⬜ |
| 16 | 查询接口与依赖组装 | `16-api-query-service` | ⬜ |
| 17 | 前后端联调与日志追踪 | `17-api-integration-logging` | ⬜ 终点 |

> Ch10–14 是 🔴 手写重灾区（LangGraph 图/节点/SQL 循环），面试最爱问。
> Ch4–9 打地基（配置、客户端、数据访问层、元数据知识库）。

---

## ✅ Ch03 — 开发环境与基础服务（已通过）

**做了什么：**
- `uv init` 建项目 + `uv add` 装 15 个依赖
- 建好 `docker/` 目录：compose + ES Dockerfile(装 IK 分词器) + IK zip + dw.sql + meta.sql + 下载 1.3GB 模型
- `docker compose up -d` 起五个容器：mysql / elasticsearch(带IK) / kibana / qdrant / embedding
- 验证：`SHOW DATABASES` 确认 dw + meta 两库自动建成

**踩过的坑（别再犯）：**
1. 系统目录 `C:\Users` 下不能建项目 → 拒绝访问 os error 5（要 cd 进自己的用户目录）
2. `asyncmy` 编译失败 → 缺 C++ Build Tools，装了「Desktop development with C++」组件后重开终端才生效
3. 文件建错层：compose 建到根目录 / embedding 目录名黏成一坨 → `./` 相对路径会失效
4. 看到 "complete/Started" 就以为成功 → 那次模型只显示 1.52kB，跑 `dir` 看到 pytorch_model.bin=1.3GB 才是真相
5. `Up` ≠ 服务就绪 → 必须实际戳（SHOW DATABASES / curl health）验证

**验收考了什么（全过）：**
- 五个服务各干什么（mysql数据+说明书 / qdrant语义召回 / es字面匹配 / embedding转向量 / kibana调试界面）
- ES 为什么 build 不 image（装 IK 中文分词器，日志证据 `Installed analysis-ik`）
- dw vs meta 分库（数仓 vs 说明书）
- Compose 替代 docker run 的两个痛点（IP会变→服务名+网络 / 配置无处存→写进文件）
- `Up` 保证什么、没保证什么

---

## ✅ Ch04 — 项目结构与配置管理（已通过）

**分支：** `04-structure-config`

**做了什么：**
- 建工程结构，写 `app/conf/app_config.py`：9 个 dataclass 描述 YAML 嵌套结构
- 手写 `load_config()` 四步链条：`structured → load → merge → to_object`，返回原生 `AppConfig` 实例
- 本机跑通并验证输出（不是"不报错"蒙的）：打印出嵌套的 `AppConfig(...)` 实例，`port=3306` 是 int 不是 str → 证明 schema 校验生效、`to_object` 转成了原生 dataclass

**踩过的坑（别再犯）：**
1. 引号坑：贴出的代码拆了引号（`"YAML_PATH"` 当成文件名）→ `FileNotFoundError`。贴原文才抓出来
2. 清尾没清干净：说"弄好了"，末尾两行调试 `print` 还在
3. 函数名不一致：说改 `load_config`，代码里还是 `load_data`
4. 定义 ≠ 执行：`def load_config():` 只定义，函数体里的错要**调用** `load_config()` 才暴露（"不报错"是因为压根没调用）
5. 缩进 3 格 vs 4 格：没跑就贴 → 一跑 `IndentationError`
6. 全角符号（复发）：全角括号 `（）`、`.Parent` 大写 → 写代码切纯英文（Win+空格）
7. Java 转 Python 坎：以为"只有 `AppConfig()` new 出来的才是对象"。实测 `type(AppConfig)` → `<class 'type'>` 跑通（class 本身就是对象），`AppConfig()` 空手造 → `TypeError: missing 7 required positional arguments`（缺值造不出实例）。**亲眼验过，不是背的。**

**验收考了什么（全过）：**
- 为什么用 dataclass 包配置，不裸读 `config['es']['host']`（运行时才炸的字符串字典 → 写代码时就有检查+提示的结构化对象）
- dataclass 怎么表达 YAML 嵌套（`file: FileConfig` 字段引用，不是 class 套 class）
- merge 顺序为什么骨架在前、YAML 在后（后盖前；骨架立结构，YAML 填值；顺带 schema 校验）
- 为什么要 `to_object`（DictConfig 绑框架 → 转回原生 dataclass，否则 9 个 dataclass 白写、IDE 不能补全）
- 为什么包成 `def load_config()`（定义 ≠ 执行，避免 import 时就跑）

---

## ✅ Ch05 — Qdrant 与 ES 接入（已通过）

**分支：** `05-qdrant-es`

**做了什么：**
- U1 Qdrant（全程 REPL）：连接 → 建 collection(`VectorParams(size=1024, distance=COSINE)`) → `upsert` 写入 → `query_points` 查询，`score=1.0`
- U2 ES（全程 REPL）：连接(`ping()`/`info()`) → 建 index → 写文档 → 查询；挖出核心坑：不给 mappings 中文被切成单字(`<IDEOGRAPHIC>`)，改 `ik_max_word`/`ik_smart` 后切出 `CN_WORD`
- U3 写成正式代码，收进 `app/clients/`：
  - `qdrant_connection.py` → `create_qdrant_client(config)`，纯依赖注入
  - `es_connection.py` → `create_es_client(config)`，host/port 用 f-string 拼成 `http://host:port` 传 `hosts=`，`info()` 验连通
- 3c 收尾：讲清客户端集中管理（一个 client 一套连接池，复用省握手）；清理测试数据 `test_collection` / `test_index`

**踩过的坑（别再犯）：**
1. 问了不跑（最突出）：`print(config.qdrant)` 要 6 次才跑；ES 参数照抄 Qdrant 签名 `host=/port=` → `TypeError: unexpected keyword argument 'host'. Did you mean 'hosts'?`。**跑一次 help() 疑问全消，别照抄别的库签名**
2. 空白输出误认成功：脚本有 print 却零输出 = 没跑到。排查序：命令漏 `-m`/`python` → `__main__` 拼对没 → 缩进 → 存盘
3. `-m` 丢了：`python -m app.clients.es_connection` 才按包路径找；漏 `-m` → `can't open file 'app.clients.es_connection'`
4. 站错环境：Python 代码敲进 PowerShell（`help(...)` 报 CommandNotFound）；REPL 里引用脚本内变量（`connection` not defined）
5. ES `https` vs `http`：本地无 TLS 用 `http`
6. print 错对象：`print(config.index())` → 应 `print(client.info())`（print 造出来的 client，用验连通的方法）
7. 名字打错：`text_index` vs `test_index`（`exists()` 才暴露）、`get_collection` vs `get_collections`（单复数）

**验收考了什么（口试 5 题，Q3/Q4 初答方向反，纠正复述后过）：**
- 懒连接：造 client ≠ 连上，必须实际 API 调用（`get_collections`/`info`）才知道
- fail fast vs fail silent：Qdrant 缺 size/distance 立刻报错；ES 缺 mappings 静默按单字切 → **静默的错比报错难查百倍**
- IK 分词：写入 `ik_max_word` 切细求召回、查询 `ik_smart` 切粗求精度（"华北地区"不拆散）
- mapping 不可改：旧数据已按旧分词器切好进倒排索引，改 mapping 不重切 → 只能新建 index + reindex
- 依赖注入 + 集中管理：config 外部传入避免重复 load；全项目共用一个 client = 一套连接池复用

---

## ✅ Ch06 — MySQL、Embedding 接入与日志（已通过）

**分支：** `06-mysql-embedding-log`

**做了什么：**
- U1 Embedding 客户端（TEI + bge-large-zh-v1.5）：四层关系（模型→TEI推理服务→客户端封装→业务调用）；懒连接延续 Ch05
- U2 MySQL 客户端（SQLAlchemy 异步）：`MySQLClientManager`（engine + session_factory），`init()` 造 engine + sessionmaker，dw/meta 两个实例各注入 config
- U3 日志系统（loguru + ContextVar）：`logger.remove → patch → add`，request_id 并发追踪

**踩过的坑（别再犯）：**
1. 库版本漂移：`HuggingFaceEndpointEmbeddings(model=URL)` 被 pydantic 拦（新版要模型ID不是URL）→ 用 `inspect.getsource()` 读本机源码 → 绕过 wrapper 直接 `AsyncInferenceClient(base_url=...)`
2. 驱动被 Windows 拦：`asyncmy` DLL load failed（应用程序控制策略阻止）→ 换 `aiomysql`（纯 Python），只改连接串前缀 `mysql+asyncmy → mysql+aiomysql`
3. 写完没保存（本章两次头号坑）：文件 0 字节 / 停在半截，import 不报错但走默认配置 → 铁律 存盘 → `dir` 看 Length + LastWriteTime；VS Code 开 auto save
4. `await` 判据：去外部（DB/网络/磁盘）才 await；本地造对象/赋值不 await（`create_async_engine` 名带 async 但只造对象、不 await）

**验收考了什么（全过）：**
- Engine/Session/sessionmaker/pool_pre_ping 分工（engine 长期活=连接池，session 一次性=事务）
- star schema（1 事实表 + 4 维度表，JOIN 接起来；对比 snowflake）
- 为什么不用 print（信息不规范 + 目的地不灵活）
- ContextVar 并发日志追踪（每条执行线各存各的值，普通全局变量会串）
- rotation/retention（切 + 删，两个必须配套）

---

## ✅ Ch06.5 — 配置密钥分离（Secrets Management，已通过）

**做了什么：**
- 把 YAML 里的真密码抠进 `.env`，YAML 留占位符 `${oc.env:DB_PASSWORD}`
- 铁律：先把 `.env` 写进 `.gitignore`，再往 `.env` 写密码（顺序反了 `git add .` 会泄露）
- 密钥注入三环：`.env` → `load_dotenv()` 灌进 `os.environ` → OmegaConf 解析 `${oc.env:...}`；`load_dotenv()` 放 `load_config()` 第一行
- `config.example.yaml` 模板给协作者（假值，进 git）

**面试料：**
- `.env` 不加密，"更安全"全靠进 `.gitignore` 永不上传
- 结构公开、秘密私藏：YAML 装说明书（进 git），`.env` 装秘密值
- git 历史里的密码：改当前文件删不掉老 commit → 密码 push 上过就当已泄露 → 真正止血是作废密码（改库密码），不是擦历史（擦不干净、性价比低）

---

## ✅ Ch07 — 元数据知识库总览与构建入口（已通过）

**分支：** `07-metadata-base-overview`

**做了什么：**
- 建 `conf/meta_config.yaml`、`app/conf/meta_config.py`（四个 dataclass：ColumnConfig/TableConfig/MetricConfig/MetaConfig）
- 入口骨架 `app/scripts/build_meta_knowledge.py`（argparse → 初始化两个 MySQL 客户端 → 建 repo → 建 service → 调 build → 关闭）
- 服务层骨架 `app/services/meta_knowledge_service.py`（读配置 → 判断 tables/metrics 分支，具体入库留 Ch08）

**面试料：**
- 四类角色分工：配置文件（给人看）/ entities（给脚本看）/ models（给数据库看）/ mapper（两边转换）
- 配置驱动："脚本负责怎么做，配置负责做哪些"（临时表/废弃表不该暴露给 Agent）
- sync 字段控制的是"字段真实取值要不要额外同步进 ES"，不是"字段要不要进知识库"
- 为什么入口脚本只调度不写逻辑（可复用性：API/测试也能调 service）

---

## ✅ Ch08 — 表与字段同步到元数据库（已通过）

**分支：** `08-metadata-table-column-sync`

**做了什么：**
- 手写完整 `_save_tables_to_meta_db` 方法（本章 🔴 核心），三段链路跑通：
  - 造 `TableInfo`（`id=table.name` 表名当唯一标识）→ 收进 list
  - 外层开 dw session 查 `get_column_types(table.name)`（一次拿整表所有字段类型 dict）
  - 内层 `for column` 造 `ColumnInfo` 8 属性（id=`f"{table.name}.{column.name}"`、type=`column_types[column.name]`、examples=dw查、role/description/alias=YAML）
  - 循环外开 meta session + `async with session.begin()` 事务，`save_table_infos`/`save_column_infos` 落库
- 修 `ListConfig is not JSON serializable`：alias 来自 OmegaConf 是 ListConfig → `OmegaConf.to_container(column.alias)` 剥壳
- 测试块接真 factory（dw+meta 两个 `client_manager.init()` + `asyncio.run`）
- **验库通过**：`table_info` 1 行、`column_info` 4 行，type/examples/alias/table_id 全对

**踩过的坑（别再犯）：**
1. 缩进定位：meta 落库块该在 for table 外（收集齐一次性落），连续错放循环内两次，靠数空格纠对 → 写循环内/外先问"每轮做一次 vs 全部完成后做一次"
2. ListConfig 不能 JSON 序列化：OmegaConf 读出的 list 带框架壳，存 JSON 列不认 → `to_container` 剥壳（同族 Ch04 `to_object`）
3. 名字手打大小写：`namw`（name）→ 类名/属性名一律复制
4. 急着往下跳 gate 题：多次想跳概念题直接写代码，被拉回（gate 防"读懂却答不出"）
5. "这是什么"套娃：table/columns/ListConfig 反复追问 → 解法"跑一遍 print 破想象"

**验收考了什么（全过）：**
- `get_column_types` 放外层（一次拿整表所有字段类型）、`get_column_values` 放内层（每字段查一次）—— 能批量拿的别循环里重复查
- ColumnInfo.id 为什么拼 `表名.字段名`（真实数仓大量同名字段，拼表名防跨表撞车）
- 来源分工：type/examples 机器可查（DW 补，避免和数仓脱节）；role/description/alias 业务语义（YAML 配）
- 事务边界放 Service 层（表+字段一起成功/失败，出块自动 commit/回滚）；`add_all` ≠ 提交
- 两个 session 连两个库（dw 只读、meta 写）不能共用

**⚠️ 衔接 Ch09 的待补：**
- 方法末尾没 `return column_info_entities_list`（教程版 `build()` 里 `column_infos = await self._save_tables_to_meta_db(...)` 拿返回值喂给 Qdrant/ES 步骤）→ Ch09 开场先补
- `build(config_path)` 入口方法壳还没搭（目前只有 `_save_tables_to_meta_db`）

---

## ⬜ 下一步：Ch09 — 字段与指标检索能力构建（向量索引写入 Qdrant）

**分支：** `09-metadata-retrieval-capability`
**学习重点：** 复用 Ch08 造好的 `column_infos`，为字段建立向量索引写入 Qdrant（元数据知识库主线第二步）
**开场动作：**
1. `docker ps` 确认 5 容器（qdrant + embedding 必须亮）
2. 确认全角切了（Win+空格）
3. **先补 Ch08 待办**：`_save_tables_to_meta_db` 末尾加 `return column_info_entities_list`
4. 贴 `09-` 分支教程原文 + 答 gate 题，再动手

---

## 我的规矩（每章提醒自己）

**四条硬规矩：**
1. 名字复制粘贴，不手打（变量名/dict key/模型 ID/collection 名/协议常量）
2. 能跑出来的先跑再说，报错逐字读，归因指向报错原文那一行
3. 贴原文不转述（报错、代码、输出全部原文，分开贴）
4. 注释规范：先讲懂再固化（我先讲清"为什么这么设计" → Claude 再固化成规范注释）；写 why 不写 what；一律英文

**代码标记：** 🟢 复制粘贴区 / 🔴 手写区（面试会问"为什么这样设计"的）/ 🟡 自己查区（dir / help / print）

**检验标准：** 「面试官现在指着这 20 行让我讲，我讲得出来吗？」讲不出来 = 这段代码等于不存在。

**内省三招：** `dir(obj)` 有哪些方法 / `help(obj.method)` 要哪些参数 / `print(结果)` 返回什么结构 —— API 会变、文档会过时、AI 会记错，这三招永远返回本机真相。