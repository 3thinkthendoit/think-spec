# 外部系统集成：think-tpad（tpad MCP）与 doc-share（docshare MCP）

两个 MCP 都需在 CodeBuddy 中注册（`tpad`、`docshare`）。绑定信息与对象映射写在 `.think-spec/config.yaml`：

```yaml
project:
  name: A
  tpad_project_id: 12
  docshare_project_id: 30
  docshare_categories: {spec: 101, change: 102, bug: 103, steering: 104}
links:
  changes: {add-email-login: {work_item: 351, doc: 8801}}   # 变更 ↔ requirement/bug ↔ 知识库文档
  specs:   {auth: {doc: 8700}}                              # capability ↔ 主规格文档
  steering: {product: {doc: 8600}}                          # steering 文件 ↔ 约定文档
```

**铁律**：任何 create 之前先查 `links`；有 ID 就 update，没有才 create，并把 ID 写回 `links`。所有写操作结果都要落到 `config.yaml`，否则下次会重复创建。反过来，`links` 里没有也不等于远端没有：创建成功但 `links` 没来得及写回（调用被取消、会话中断）时会留下孤儿对象，所以 create 之前还要按名字在远端查一次（工作项见下文「工作项查重与幂等」）。`spec_cli.py plan` 本身是只读查询，不登记任何东西；只有带 `--mark` 且即将真正发起 create 的那次运行才会把操作登记到 `.think-spec/.pending_ops.json`，`link` 写回时清除；会话中断后 `status` 会直接列出「未完成的外部操作」及其幂等键 / 查重词，先按它查重复用再决定是否重建，确认放弃时用 `plan <change> --clear` 清掉。`.pending_ops.json` 与 `config.yaml` 的读改写没有加锁，不要并行跑两个 archive / link。

## 1. think-tpad（tpad MCP）

| 工具 | 用途 | 何时调用 |
|---|---|---|
| `tpad_get_project` | 按 ID 核对项目（名称 / 角色 / canRead） | init 绑定时；ID 取自页面 URL `/tpad/projects/<id>` |
| `tpad_get_work_item` | 读详情；**返回里带 `transitions[]`（可用流转：to/label/allowed/reason/requiresReason）** | 每次流转前、对比镜像是否被改过 |
| `tpad_create_work_item` | 建 `requirement`（add-/change-/remove-*）或 `bug`（fix-*） | proposal 阶段 1 用户确认后 |
| `tpad_update_work_item` | 更新已有工作项；**必须带 `version`**，先 `tpad_get_work_item` 取 | change-* 的 requirement；镜像过期 |
| `tpad_transition_work_item` | 流转状态（内部先读 version 与可用性，不可用直接返回原因） | apply 开始、archive 完成 |
| `tpad_create_comment` | 追加设计/任务摘要、仓库路径 | proposal 阶段 2、3 |

**密钥范围（后端硬性规则）**：开放 API 密钥只能调用带项目 ID 的接口（`/projects/:id/...`），`GET /projects` 列表对它恒为 403 `TOKEN_PROJECT_SCOPE`——所以不能按名字搜项目，ID 只能由用户从页面 URL 提供。项目级密钥只能访问自己那个项目（否则 `TOKEN_SCOPE`）；用户级密钥可访问该用户有权限的所有项目。

### 请求体形状（后端严格解码，多一层 / 少一层都是 422 `INVALID_JSON`）

| 工具 | body 形状 |
|---|---|
| `tpad_create_work_item` | 扁平：`{type, title, description, descriptionFormat: "markdown", assigneeId, verifierId, ...}`；不传 `descriptionFormat` 默认按纯文本展示，镜像描述里的列表 / 代码块会失真 |
| `tpad_update_work_item` | **`fields` 包一层**：`{version: <当前 version>, fields: {assigneeId: 1, verifierId: 1}}` |
| `tpad_create_comment` | `{body: "正文", format: "markdown"}` |
| `tpad_transition_work_item` | `{to: "<目标状态>"}`，可选 `reason` / `overrideActor` |

### 状态映射（init 配置，命令 skill 直接查表，不按关键词猜）

- `config.yaml` 的 `project.tpad_states` 是三个语义键到项目实际状态名的映射：`{confirmed: ready, in_progress: in_progress, done: done}`。init 时从 `tpad_get_project` 返回的 `bindings[]`（每种工作项类型的 `states[]`）取状态列表，给用户确认后写入；没配置时才退回按标签关键词匹配，匹配不到就把状态列表给用户选。
- 流转前仍必须 `tpad_get_work_item` 读 `transitions[]`，确认目标状态在 `allowed` 里；不在就不流转。
- **多步流转**：目标状态不在 `allowed`、但沿着 `allowed` 能走到（如敏捷模板 `in_progress → ready_for_test → testing → done`），逐步执行、每步重新读 `transitions[]`，最多 3 步；任何一步需要不满足的 reason / 操作者就停下报告。
- **bug 与需求的流转不同**：`project.tpad_states` 只映射需求的状态键。敏捷模板的 bug 是 `new → confirmed → fixing → verifying → closed`（`fixing`/`verifying` 不会出现在映射里），归档时按 `transitions[]` 的 label 走，不要套需求的那套键。`verifying → closed` 要求操作者是验证人且不是修复人：密钥用户自己修自己验的 bug 到 `verifying` 就会报 `TRANSITION_ACTOR_MISMATCH`，这是正常的职责分离，停下报告给用户，由用户决定换验证人或明确同意 `overrideActor`。

### 操作者规则（流转失败最常见的原因）

- `ready → in_progress` 要求操作者 = 工作项负责人；`in_progress → ready_for_test` 要求操作者 = 验证人。密钥的操作者 = 密钥所属用户。
- `project.tpad_user_id`（init 时问用户，Think-TPAD 个人中心可查）存在时，`tpad_create_work_item` 直接带 `assigneeId` 与 `verifierId` = 该 ID。
- 流转报 `TRANSITION_ACTOR_MISMATCH` → `tpad_update_work_item` 把 `fields.assigneeId`（或 `verifierId`）设为 `tpad_user_id` 后重试；没有 `tpad_user_id` 就问用户。`overrideActor` 只在用户明确同意时使用。
- `in_progress → ready_for_test` 缺验证人报 `REQUIRED_FIELD_MISSING`：同样 `tpad_update_work_item` 设 `fields.verifierId` 后重试。apply 阶段开始实现时就一并把 `assigneeId` 与 `verifierId` 补齐，不要拖到归档的多步流转里才暴露。
- `tpad_get_project` 返回很大（含每种工作项的完整 `fieldTemplates`，约 15k token），init 只需要其中的 `name` 与 `bindings[].states`，读完即用，不要把整段原样转述给用户。

### 待补推与幂等补推

- `spec_cli.py status`（无参）与 `spec_cli.py pending` 会列出两类对象：**待补推**（`links` 里没有文档 ID：有内容的 steering、每个有需求的主规格、每个已归档变更；判定看的是 `doc`，只有 `work_item` 仍算待补推）和**待刷新**（已有 `doc`，但 `link` 写回时记下的 `doc_hash` 与当前导出内容不一致，即本地改过而知识库没跟上；老链接没记哈希的无法判定，跳过）。`project.docshare_project_id` 未绑定时 `pending` 直接说明"未绑定"，`pending --json` 输出 `[]`。
- `pending --json` 每项带 `mode`：`create`（`doc_id` 为空 → `docshare_create_doc`，成功后 `link` 写回新 ID）或 `update`（`doc_id` 非空 → `docshare_update_doc`，不要对它再 create；推送成功后仍要 `link <links路径> <同一 doc_id>` 一次，否则 `doc_hash` 不更新会一直显示待刷新）。
- 写回链接一律用 `spec_cli.py link <links 路径> <ID> [--field doc|work_item|version]`（默认 `doc`；建完工作项用 `--field work_item`），不要手改 `config.yaml`。它会校验名称与目标存在、ID 为正整数，保持原换行符与注释，写 `doc` 时自动记录 `doc_hash`，并清除 plan 登记的未完成操作。
- 推送单个对象前可运行 `spec_cli.py plan <change> --action doc` 或 `spec_cli.py plan --spec <capability>`，输出 `action`（create/update）、标题、分类与正文；进行中的变更返回 `action: skip`（不推知识库）。`<change>` 与 `--spec` 只能给一个。
- 变更记录不内嵌合并后的主规格全文，只在「涉及的主规格」下列出 capability 与 `links.specs.<capability>.doc` 的文档 ID：主规格已有独立文档，内嵌会让多 capability 的变更记录成倍膨胀，且随主规格更新而过期。需要自包含文档时用 `export <name> --with-specs`。

### requirement / bug 描述的生成（只读镜像）

描述骨架由 `spec_cli.py plan <change> --action work-item` 生成（JSON），AI 只需把 `description` 里标注「AI 补」的句子填上（摘要/现象），其余小节机械生成、不要改动，结构与标记每次一致（漂移检测依赖它）：

```
【摘要】proposal「为什么 + 目标」各 1–2 句
【验收标准】proposal 中的条目（保留勾选状态）
【场景】增量中每条需求的 Scenario 标题
【涉及能力】capability 列表
【规格路径】.think-spec/changes/<change>/（仓库相对路径）
<!-- think-spec 镜像，修改请走 think-spec-proposal -->
```

`fix-*` 的 bug 描述：现象（来自用户描述）→ 期望行为（增量里的 MODIFIED/ADDED 场景）→ 规格路径。

### 状态流转规则

1. 流转前必须 `tpad_get_work_item`，从 `transitions[]` 里按 **label 关键词** 选目标，不要凭记忆写 `to`：
   - 需求确认：评审 / 确认 / 已计划 / 待开发
   - 开始实现：开发中 / 进行中 / 处理中 / 修复中
   - 归档完成：已完成 / 完成 / 已交付 / 已解决
   - 删除需求：已取消 / 已关闭
2. 只允许"向前"：目标必须在 `transitions[]` 且 `allowed !== false`；不匹配就不流转，列出可选项问用户。
3. **不覆盖人设状态**：当前状态是 已挂起 / 已取消 / 已关闭 / 已拒绝 时不做任何流转，报告并询问。
4. `requiresReason` 为 true 时 reason 必填，写变更名 + 一句话（如 `add-email-login 实现完成，已归档`）。
5. 不用 `overrideActor`，除非用户明确要求。

### 变更名前缀 → 工作项类型

| 前缀 | 工作项 | 归档时动作 |
|---|---|---|
| `add-*` / `change-*` | requirement | 流转到"已完成"；含 REMOVED 的 change-* 若整条需求被删则转"已关闭" |
| `remove-*` | 更新原 requirement（若能找到），否则新建一条说明删除 | 流转到"已取消/已关闭" |
| `fix-*` | bug | 流转到"已解决"（"已验证/关闭"留给人） |

### 镜像漂移检测

proposal 阶段 1 开头，若 plan 输出的 `action` 是 `tpad_update_work_item`：`tpad_get_work_item` 取最新 `version` 与描述，核对描述含 `mirror_marker`（plan 原样给出）。没有 → 说明有人在界面上改过，停下来把差异给用户。`version` 直接用刚取到的值；`last_known_version` 只是上次写回时的参考（`link <path> <version> --field version` 记录），与远端不一致说明别处改过，先看差异再更新。

### 工作项查重与幂等

`tpad_create_work_item` 的 `idempotencyKey` 缺省是"每次调用自动生成"，重试时后端会当成一个新请求——只靠缺省值防不了重复创建。后端的幂等记录按（操作者, 项目, 键）保存 24 小时：同键同内容返回上次的结果，同键不同内容报 `409 IDEMPOTENCY_CONFLICT`。每次新建工作项前先运行 `spec_cli.py plan <change> --action work-item`：幂等键、查重词、镜像标记、`descriptionFormat`、`assigneeId` / `verifierId` 全部由它算好，原样传给 MCP，不要自己拼。确认要创建时再运行一次 `plan <change> --action work-item --mark`，它会在 `.think-spec/.pending_ops.json` 登记"即将 create"，`link --field work_item` 写回时自动清除。然后按顺序做：

1. `links.changes.<change>.work_item` 有值 → 直接用，不创建。
2. `tpad_list_work_items`，`q` 传变更名。镜像的标题以 `<change>` 开头、描述的【规格路径】也含变更名，两者都能命中。对命中项看两个条件：标题以 `<change>` 开头，且描述末尾有 `think-spec 镜像` 标记。都满足 → 复用这条，`spec_cli.py link changes.<change> <ID> --field work_item` 补写 `links`。
3. 只是变更名相同、但没有镜像标记的，是人或别的工具建的工作项：列给用户确认用哪条，不要直接接管。
4. 命中多条镜像 → 保留 ID 最小的一条，其余告知用户在界面删除；MCP 没有删除工具。
5. 以上都没有 → 创建，并把 `idempotencyKey` 写成固定值 `think-spec-<change>-work-item`，让同一步内的原样重试被后端幂等拦住。
6. 创建调用被取消 / 超时 / 报错、结果未知时，不要立刻重发：回到第 2 步确认服务端确实没建成再重试。
7. 返回 `IDEMPOTENCY_CONFLICT`（24 小时内同键但描述变了，例如镜像被删后重建）：先做第 2 步，确实没有镜像就不带 `idempotencyKey` 重发一次，并在 proposal 的"外部同步"小节记一笔。

## 2. doc-share（docshare MCP）

| 工具 | 用途 |
|---|---|
| `docshare_list_projects` | 按名字找知识库；找不到 → 直接 `docshare_create_project` 创建（不询问），失败才留空并说明 |
| `docshare_list_categories` / `docshare_create_category` | 保证 4 个分类存在：主规格 / 变更记录 / Bug 修复 / 项目约定。**分类属于用户、跨项目共享**（doc-share 的 Category 没有 project_id），同名已存在就复用，只有缺失才创建；多个项目共用这 4 个 |
| `docshare_create_doc` / `docshare_update_doc` | 发布文档；`content` 来自 CLI 导出 |
| `docshare_search_docs` | 回答"知识库里怎么规定"时先检索再 `docshare_get_doc`；RAG 需服务端 PG + pgvector + embedding，否则为关键词 |

### 知识库结构与文档命名

```
doc-share
├── Project「<项目名>」            ← 知识库，一个 think-tpad 项目一个；文档靠 project_id 归入
└── Category（全局、跨项目共享）  ← 只是文档的第二维度标签
    ├── 主规格     ├── 变更记录     ├── Bug 修复     └── 项目约定
```

项目隔离靠 `project_id`：检索时必须传 `project_id`，否则会搜到别的项目；分类只用于界面上跨项目按类型浏览。

| 文档 | 标题 | 分类 | 内容来源 | 何时 |
|---|---|---|---|---|
| 项目约定 ×3 | `约定: 产品` / `技术` / `结构` | steering | `steering/*.md` 原文 | init；archive 时若 steering 有改动则 update |
| 主规格 | `规格: <capability>` | spec | `export-spec <capability>` | 每次 archive 后对涉及的 capability update |
| 变更记录 | `变更: <name>（YYYY-MM-DD）` | change / bug | `export <name>`（归档后；只列涉及的主规格与文档 ID，不内嵌全文） | archive |

### 推送规则

- 先按 `links` 找 ID；无 ID 时用 `docshare_list_docs`（project_id + category_id）按标题查重，再决定 create/update。
- 变更记录**只在归档后**创建一次，不更新进行中的变更。
- doc-share 推送失败不阻塞本地归档：记录到 `proposal.md` 末尾的"知识库同步"小节，下次 `think-spec-status` 提示补推。
- 对外文档不包含本地绝对路径与密钥。

## 3. 阶段 ↔ 外部动作一览

```
init     绑定项目ID → 查/建知识库与分类 → 发布 steering
proposal ①确认后 create/update 工作项 + 流转"确认"  ②③评论追加摘要
apply    开始：流转"开发中"
archive  本地 sync+archive → 流转"完成" → upsert 主规格 → create 变更记录 → 写回 links
status   额外显示：绑定是否完整、每个变更的工作项/文档 ID、待补推的文档
```
