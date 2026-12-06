# Think Spec

[中文](README.md) | [English](README.en.md)

规格驱动开发（Spec-Driven Development）技能集。结合 Kiro 的三阶段流程（需求 → 设计 → 任务）与 OpenSpec 的规格结构（主规格 / 变更增量 / 归档），并通过 MCP 与 think-tpad、doc-share 联动。

> 原则：**先想清楚再写代码，规格是真相，代码是规格的实现。**

## 目录

- [特性](#特性)
- [前置条件](#前置条件)
- [安装](#安装)
- [三个系统的分工](#三个系统的分工)
- [快速上手](#快速上手)
- [Skill 使用详解](#skill-使用详解)
- [CLI 参考](#cli-参考)
- [目录结构](#目录结构)
- [规格写法速查](#规格写法速查)
- [配置说明](#配置说明)
- [硬性规则](#硬性规则)
- [常见问题](#常见问题)
- [测试](#测试)

## 特性

- 三阶段流程：需求（EARS 句式 + 场景）→ 设计 → 任务，每个阶段等用户确认后才进入下一阶段。
- 主规格 + 增量 + 归档：当前系统的真相只存于 `specs/`，变更通过 `ADDED / MODIFIED / REMOVED` 增量表达，归档时合并。
- 外部联动：需求 / bug 镜像到 think-tpad 并流转状态；归档后的主规格与变更记录沉淀到 doc-share 知识库。
- 存量项目支持：可扫描现有代码反推主规格。
- 零依赖 CLI：`scripts/spec_cli.py` 只用 Python 标准库，负责校验、合并、归档、导出。

## 前置条件

| 依赖 | 说明 |
|---|---|
| Python 3 | 运行 `spec_cli.py` |
| 支持 Skill 的 AI 环境（如 CodeBuddy） | 加载 skill 并识别斜杠命令 |
| `tpad` MCP（可选） | 连接 think-tpad，管理 requirement / bug 工作项 |
| `docshare` MCP（可选） | 连接 doc-share，沉淀与检索知识库 |

两个 MCP 未注册时，本地流程（规格、变更、校验、归档）仍可完整使用，外部推送会被标为"待补推"。

## 安装

本仓库是**总览与共享资源**（skill 名 `think-spec`），具体操作由 5 个命令 skill 承担：

```
think-spec-init  think-spec-proposal  think-spec-apply  think-spec-archive  think-spec-status
```

命令 skill 通过 `../think-spec/` 引用本目录，因此**必须与 `think-spec` 放在同一个 skills 目录下**（用户级或项目级均可），例如：

```
<skills 目录>/
├── think-spec/              # 本目录
├── think-spec-init/
├── think-spec-proposal/
├── think-spec-apply/
├── think-spec-archive/
└── think-spec-status/
```

## 三个系统的分工

```
AI 会话（CodeBuddy）
 ├─ think-spec skills ──► 本地 .think-spec/        精确的需求真相（EARS + 场景 + 增量）
 ├─ tpad MCP        ──► think-tpad 项目            requirement / bug 工作项 + 状态流转
 └─ docshare MCP    ──► doc-share 项目知识库        主规格 / 变更记录 / 约定（沉淀与检索）
```

- **本地是真相**；think-tpad 的 requirement 描述是**只读镜像**，改需求必须走 `think-spec-proposal`。
- doc-share 是归档后的沉淀，用于检索"知识库里怎么规定的"。
- 工具契约、字段映射、状态流转规则详见 [`references/integrations.md`](references/integrations.md)。

## 快速上手

在目标项目中，用斜杠命令依次执行：

```
1. @command://think-spec-init                       # 一次性初始化
2. @command://think-spec-proposal 支持邮箱登录        # 写需求 → 设计 → 任务（每阶段确认）
3. @command://think-spec-apply add-email-login      # 按任务清单逐项实现
4. @command://think-spec-archive add-email-login    # 校验、合并、归档、推送
```

随时用 `@command://think-spec-status` 查看进度。也可以直接用自然语言（如"新建一个变更：支持邮箱登录"），AI 会按下表自动分流。

```
think-spec-init ──► think-spec-proposal ──► think-spec-apply ──► think-spec-archive
   (一次)            需求→设计→任务         逐项实现并勾选        校验→合并→归档→推送
                    建 requirement/bug       流转开发中           流转完成 + 知识库
                              think-spec-status 随时可查
```

## Skill 使用详解

### 命令总览

| 命令 | 对应 OpenSpec | 做什么 | 外部动作 |
|---|---|---|---|
| `think-spec-init` | `/openspec:init` | 创建 `.think-spec/`，绑定 think-tpad 与 doc-share，提炼 steering，存量项目反推主规格 | 查/建知识库，复用或补建 4 个全局分类，发布 steering |
| `think-spec-proposal` | `/openspec:proposal` | 需求 → 设计 → 任务，每阶段等用户确认 | 建/更新 requirement 或 bug，流转"确认" |
| `think-spec-apply` | `/openspec:apply` | 按 `tasks.md` 逐项实现并勾选 | 流转"开发中" |
| `think-spec-archive` | `/openspec:archive` | 校验 → 勾选验收标准 → 合并主规格 → 归档 | 流转"完成"，推主规格与变更记录到知识库 |
| `think-spec-status` | `/openspec:status` | 只读查看主规格、变更进度、绑定完整性、待补推文档 | 只读 |

### 意图自动分流

| 你说的 | 执行的命令 |
|---|---|
| 项目没有 `.think-spec/` | `think-spec-init` |
| 有代码但 `specs/` 为空 | `think-spec-init`（存量生成） |
| 新功能 / 改需求 / 删功能 / 修 bug（有行为变化） | `think-spec-proposal`，确认后再 `think-spec-apply` |
| "实现 / 继续 `<change>`" | `think-spec-apply` |
| "完成 / 收尾 / 归档 `<change>`" | `think-spec-archive` |
| 只问规格内容、进度，或"知识库里怎么规定的" | `think-spec-status` |

> 无行为变化的改动（纯重构、格式化、typo）不建变更，直接做。

### 1. `think-spec-init` —— 初始化（每个项目一次）

**何时用**：项目还没有 `.think-spec/`，或有代码但没有主规格。

**触发语**：`@command://think-spec-init`、"初始化规格"、"绑定项目"、"init spec"。

**流程**：

1. 创建 `.think-spec/`（`steering/`、`specs/`、`changes/archive/`、`config.yaml`）。
2. 绑定 think-tpad 项目：向你要项目 ID（取自页面 URL `/tpad/projects/<id>`），用 `tpad_get_project` 核对，并确认 `tpad_states` 状态映射；可选填写 `tpad_user_id`（个人中心可查）用于自动设置负责人 / 验证人。
3. 绑定 doc-share 知识库：按项目名查找，没有则自动创建；保证 4 个分类（主规格 / 变更记录 / Bug 修复 / 项目约定）存在，同名复用。
4. 提炼 steering（`product.md`、`tech.md`、`structure.md`），并发布到知识库。
5. 存量项目：扫描代码，反推 `specs/<capability>/spec.md`（见 [`references/brownfield.md`](references/brownfield.md)）。

**产出**：`.think-spec/` 目录、填好的 `config.yaml` 与 steering。

### 2. `think-spec-proposal` —— 新建变更（三阶段）

**何时用**：任何有行为变化的改动——新功能、改需求、删功能、修 bug。

**用法**：`@command://think-spec-proposal <一句话描述>`，例如 `@command://think-spec-proposal 支持邮箱登录`。

**变更名前缀决定类型**：

| 前缀 | 含义 | think-tpad 工作项 | doc-share 分类 |
|---|---|---|---|
| `add-*` | 新功能 | requirement | 变更记录 |
| `change-*` | 调整需求 | 更新原 requirement | 变更记录 |
| `remove-*` | 删除功能 | 原 requirement 流转"已取消 / 已关闭" | 变更记录 |
| `fix-*` | 修 bug | bug | Bug 修复 |

变更名只能用小写字母、数字、`-`、`_`，且以字母或数字开头。

**三个阶段**（每阶段结束 AI 会停下等你确认，你可以要求修改后再继续）：

| 阶段 | 产出文件 | 内容 | 外部动作 |
|---|---|---|---|
| ① 需求 | `proposal.md` + `specs/<capability>/spec.md` 增量 | 为什么做、EARS 需求、场景、验收标准 | 确认后建/更新 requirement 或 bug，流转"确认" |
| ② 设计 | `design.md` | 方案、接口变更、风险 | 评论追加设计摘要 |
| ③ 任务 | `tasks.md` | 任务清单，每项用 `- **Requirements**: 名1, 名2` 引用需求 | 评论追加任务摘要 |

**要点**：

- 在你确认之前，AI 不会写任何实现代码。
- 若该变更已有 think-tpad 工作项，开头会检测镜像是否被人在界面上改过，有差异会停下来给你看。
- 完成后可用 `validate` 检查增量格式与任务引用。

### 3. `think-spec-apply` —— 实现

**何时用**：提案三阶段都已确认后。

**用法**：`@command://think-spec-apply <change>`，或说"继续实现 `<change>`"。

**流程**：

1. 读取 `proposal.md`、`design.md`、`tasks.md` 与 steering。
2. 补齐 think-tpad 工作项的负责人 / 验证人，流转到"开发中"（只按 `transitions[]` 流转）。
3. 按 `tasks.md` 逐项实现，每完成一项勾一项（`- [x]`）。
4. 对照需求场景自检。

**产出**：代码 + 全部勾选的 `tasks.md`。可随时中断，下次 `apply` 从未勾选的任务继续。

### 4. `think-spec-archive` —— 收尾归档

**何时用**：所有任务完成并验证通过。

**用法**：`@command://think-spec-archive <change>`，或说"完成 / 归档 `<change>`"。

**流程**：

1. `validate` 校验增量与任务引用。
2. 勾选 `proposal.md` 中的验收标准。
3. `sync`：把增量合并进主规格（`ADDED` 新增、`MODIFIED` 整段替换、`REMOVED` 删除）。
4. `archive`：移动到 `changes/archive/<日期>-<change>/`。任务未全部完成会被拒绝（需 `--force`）。
5. 流转 think-tpad 工作项到"完成"（bug 到"已解决"，"已验证 / 关闭"留给人）。
6. 推送到 doc-share：更新涉及的主规格文档、创建变更记录文档，并写回 `links`。

**注意**：推送失败不阻塞本地归档，缺失的文档会在 `status` / `pending` 中列为"待补推"。

**并发保护**：`new` 会把主规格各需求块的哈希记到 `changes/<change>/.basis.json`。归档前若同一条需求已被别的归档改过，`validate` / `archive` 会报"基线偏离"并拒绝合并（之前是静默覆盖）；对照最新主规格更新增量后重试，或确认无误加 `--force`。

**文档过期检测**：`link` 写回文档 ID 时会记录当时内容的哈希（`doc_hash`）。之后主规格 / 约定再被改动，`status` / `pending` 会把它列为"待刷新"（`mode=update`）。`docshare_update_doc` 推送后要用同一 ID 再 `link` 一次刷新哈希，否则会一直显示待刷新。

### 5. `think-spec-status` —— 只读查看

**何时用**：想看进度、规格内容、绑定是否完整，或查知识库。

**用法**：`@command://think-spec-status`，或问"有哪些变更 / 进度如何 / 知识库里怎么规定的"。

**显示内容**：主规格的 capability 与需求数、进行中变更的任务进度与校验结果、think-tpad / doc-share 绑定完整性、每个变更的工作项 / 文档 ID、待补推文档。回答"知识库里怎么规定"时会先 `docshare_search_docs`（带 `project_id`）再读取全文。

### 典型场景

**A. 新项目 / 第一次使用**

```
@command://think-spec-init
```

**B. 加一个新功能**

```
@command://think-spec-proposal 支持邮箱登录      # 确认需求 → 确认设计 → 确认任务
@command://think-spec-apply add-email-login
@command://think-spec-archive add-email-login
```

**C. 修 bug**

```
@command://think-spec-proposal fix: 登录后会话立即过期   # 变更名将以 fix- 开头
@command://think-spec-apply fix-session-expire
@command://think-spec-archive fix-session-expire
```

**D. 调整 / 删除已有需求**：用 `change-*` / `remove-*`。MODIFIED 必须整段重写需求；REMOVED 必须写 `**Reason**` 和 `**Migration**`。

**E. 补推知识库**：外部推送失败后，`pending --json` 列出缺失（`mode=create`）与过期（`mode=update`）项，AI 调 `docshare_create_doc` / `docshare_update_doc` 并用 `link` 写回 ID。

## CLI 参考

```bash
python -X utf8 <skill_dir>/scripts/spec_cli.py <cmd>
```

`<skill_dir>` 为 `SKILL.md` 所在目录；`-X utf8` 避免 Windows GBK 控制台乱码。命令在目标项目目录下运行。

| 命令 | 说明 |
|---|---|
| `init` | 在当前目录创建 `.think-spec/`（上级已有则拒绝嵌套） |
| `new <change>` | 从模板创建变更（`proposal.md` / `design.md` / `tasks.md`），并记录主规格基线哈希 |
| `list` | 列出主规格与进行中的变更 |
| `status [change]` | 任务进度与校验结果；无参时附带待补推 / 待刷新文档与未完成的外部操作 |
| `validate <change>` | 校验增量格式、需求名、任务引用；主规格在创建变更后被改过会报"基线偏离" |
| `sync <change> [--force]` | 把增量合并进主规格 |
| `archive <change> [--force]` | 合并并归档；任务未完成需 `--force` |
| `check [capability]` | 检查主规格自身格式 |
| `export <change> [--with-specs]` | 导出变更记录（供推送知识库）；归档后只列涉及的主规格与文档 ID，`--with-specs` 才内嵌主规格全文 |
| `export-spec <capability>` | 导出主规格（供推送知识库） |
| `pending [--json]` | 列出待补推（缺文档 ID，`mode=create`）与待刷新（本地内容已变，`mode=update`）的文档 |
| `link <links路径> <id> [--field doc\|work_item\|version]` | 把外部对象 ID 写回 `config.yaml`，保持注释与换行；写 `doc` 时记录内容哈希 |
| `plan <change> [--action work-item\|doc\|all]` / `plan --spec <cap>` | 生成外部操作参数（幂等键、查重词、镜像描述骨架、标题 / 正文）；`--mark` 登记未完成操作，`--clear` 清除 |

## 目录结构

本仓库：

```
think-spec/
├── SKILL.md              # skill 入口：总览、工作流决策、硬性规则
├── README.md / README.en.md
├── scripts/spec_cli.py   # CLI
├── references/           # spec-format / steering / brownfield / integrations
├── assets/               # init / new 使用的模板（steering、change、config.yaml）
└── tests/test_cli.py
```

目标项目中的 `.think-spec/`：

```
.think-spec/
├── config.yaml          # 流程开关 + 项目绑定 + links（变更 ↔ 工作项 ↔ 文档）
├── steering/            # 项目长期约定（每次都读）
│   ├── product.md       #   给谁用、解决什么、不做什么
│   ├── tech.md          #   技术栈、编码 / 测试约定
│   └── structure.md     #   目录组织、新代码放哪
├── specs/               # 主规格：当前系统"实际如此"的真相
│   └── <capability>/spec.md
└── changes/             # 进行中的变更
    ├── <change-name>/
    │   ├── proposal.md  #   为什么做 + 需求(EARS) + 验收标准
    │   ├── design.md    #   方案、接口变更、风险
    │   ├── tasks.md     #   任务清单，每项引用需求名
    │   └── specs/<capability>/spec.md   # 增量：ADDED / MODIFIED / REMOVED
    └── archive/         # 已完成变更，按日期归档
```

## 规格写法速查

**EARS 句式**（一条需求只说一件事，不写实现细节，可验证）：

```
当 <触发条件> 时，系统应 <行为>。
系统应 <始终成立的行为>。
在 <状态> 下，若 <条件>，系统应 <行为>。
```

**场景**：每条需求至少一条正常路径，有分支的补异常路径。

```markdown
#### Scenario: 密码错误
- **WHEN** 用户输入错误密码
- **THEN** 显示"邮箱或密码错误"，不透露是哪一项错误
```

**增量标记**：

| 标记 | 何时用 | 校验规则 |
|---|---|---|
| `## ADDED Requirements` | 主规格里没有的新需求 | 名字不能与主规格重复 |
| `## MODIFIED Requirements` | 改动已有需求 | **整段重写**，名字必须已存在 |
| `## REMOVED Requirements` | 删除需求 | 名字必须已存在，写 `**Reason**` 与 `**Migration**` |

需求名在 capability 内唯一，不要改名（改名 = REMOVED + ADDED）。完整示例见 [`references/spec-format.md`](references/spec-format.md)。

## 配置说明

`.think-spec/config.yaml` 主要字段：

| 字段 | 说明 |
|---|---|
| `project.name` | 项目名，与 think-tpad 项目名一致 |
| `project.tpad_project_id` | think-tpad 项目 ID |
| `project.tpad_states` | 语义键 → 实际状态名，如 `{confirmed: ready, in_progress: in_progress, done: done}` |
| `project.tpad_user_id` | 密钥所属用户 ID（可选），用于自动设置负责人 / 验证人 |
| `project.docshare_project_id` | doc-share 知识库 ID |
| `project.docshare_categories` | `spec` / `change` / `bug` / `steering` 四个分类 ID |
| `links` | 变更 / 主规格 / steering ↔ 工作项 / 文档 ID 的映射，**自动维护，勿手改**（用 `link` 命令） |
| `confirm_between_phases` | 阶段间是否必须等确认（默认 `true`） |
| `require_task_refs` | 每个任务是否必须引用需求（默认 `true`） |
| `require_all_tasks_done` | 归档前是否要求任务全部完成（默认 `true`） |
| `tpad_requirement_readonly` | think-tpad requirement 描述是否为只读镜像（默认 `true`） |

## 硬性规则

- 不在主规格里直接写"应该如此"的内容；改主规格只能通过 `sync`。
- 不跳过阶段确认；用户确认前不写实现代码。
- `MODIFIED` 必须整段重写需求，不能只写差异。
- 需求名在 capability 内唯一；删除需求必须写 `Reason` 与 `Migration`。
- 任何外部写操作前先查 `links`：有 ID 就 update，没有才 create，并写回 ID。
- 状态流转前必须 `tpad_get_work_item`，只按返回的 `transitions[]` 流转，不覆盖人设的挂起 / 取消 / 关闭状态。
- 外部推送失败不阻塞本地流程，由 `status` / `pending` 列为待补推。

## 常见问题

**Q：命令 skill 找不到 `think-spec`？**
确认它们都在同一个 skills 目录下，命令 skill 通过 `../think-spec/` 引用。

**Q：不用 think-tpad / doc-share 可以吗？**
可以。不绑定时本地流程完整可用；`project` 段留空即可，外部动作会被跳过或标为待补推。

**Q：流转报 `TRANSITION_ACTOR_MISMATCH`？**
操作者（密钥所属用户）必须是工作项的负责人或验证人。设置 `project.tpad_user_id`，或让 AI 用 `tpad_update_work_item` 补齐 `assigneeId` / `verifierId`。`overrideActor` 仅在你明确同意时使用。

**Q：改了 think-tpad 里的需求描述会怎样？**
描述是只读镜像，下次 proposal 会检测到镜像标记丢失并停下来给你看差异。改需求请走 `think-spec-proposal`。

**Q：归档提示"已有同名的归档变更"？**
变更名在归档中必须唯一，请改名（如 `add-email-login-2`）。

**Q：Windows 下 CLI 输出乱码？**
使用 `python -X utf8 ...` 运行。

## 测试

```bash
python -X utf8 -m unittest discover -s tests -v
```
