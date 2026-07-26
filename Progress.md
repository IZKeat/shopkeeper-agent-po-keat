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
| 6 | MySQL、Embedding 接入与日志 | `06-mysql-embedding-log` | ⬜ **下一章** |
| 7 | 元数据知识库总览 | `07-metadata-base-overview` | ⬜ |
| 8 | 表与字段同步到元数据库 | `08-metadata-table-column-sync` | ⬜ |
| 9 | 字段与指标检索能力构建 | `09-metadata-retrieval-capability` | ⬜ |
| 10 | 问数智能体工作流骨架 | `10-agent-workflow-skeleton` | ⬜ 🔴 LangGraph 核心 |
| 11 | 关键词抽取与多路召回 | `11-agent-keyword-multi-recall` | ⬜ 🔴 |
| 12 | 召回合并与上下文构建 | `12-agent-merge-retrievals` | ⬜ 🔴 |
| 13 | SQL 生成前的过滤补全 | `13-agent-filter-extra-context` | ⬜ 🔴 |
| 14 | SQL 生成与执行闭环 | `14-agent-sql-loop` | ⬜ 🔴 核心中的核心 |
| 15 | API 基础与 FastAPI | `15-api-streaming-basics` | ⬜ |
| 16 | 查询接口与依赖组装 | `16-api-query-service` | ⬜ |
| 17 | 前后端联调与日志追踪 | `17-api-integration-logging` | ⬜ 终点 |

> Ch10–14 是 🔴 手写重灾区（LangGraph 图/节点/SQL 循环），面试最爱问。
> Ch4–9 打地基（配置、客户端、数据访问层）。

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

## ⬜ 下一步：Ch06 — MySQL、Embedding 接入与日志

**分支：** `06-mysql-embedding-log`
**学习重点：** （开课前先查分支教程原文，不凭记忆编）
**开场动作：** 开 Docker（mysql + embedding 要亮）→ 确认全角切了（Win+空格）→ 贴 `06-` 分支教程原文 + 答 gate 题，再动手

---

## 我的规矩（每章提醒自己）

**三条硬规矩：**
1. 名字复制粘贴，不手打（变量名/dict key/模型 ID/collection 名/协议常量）
2. 能跑出来的先跑再说，报错逐字读，归因指向报错原文那一行
3. 贴原文不转述（报错、代码、输出全部原文，分开贴）

**代码标记：** 🟢 复制粘贴区 / 🔴 手写区（面试会问"为什么这样设计"的）/ 🟡 自己查区（dir / help / print）

**检验标准：** 「面试官现在指着这 20 行让我讲，我讲得出来吗？」讲不出来 = 这段代码等于不存在。

**内省三招：** `dir(obj)` 有哪些方法 / `help(obj.method)` 要哪些参数 / `print(结果)` 返回什么结构 —— API 会变、文档会过时、AI 会记错，这三招永远返回本机真相。