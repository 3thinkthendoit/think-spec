---
name: think-spec
description: 规格驱动开发（Spec-Driven Development）总览与共享资源。先写需求、设计、任务，再实现代码；用长期有效的"主规格 + 变更增量 + 归档"维护系统真相，并通过 MCP 把需求镜像到 think-tpad、把归档沉淀到 doc-share 知识库。当用户要求"写规格/spec/需求文档/技术方案"、"spec 驱动/先设计再写"、"初始化规格/think-spec"、"新建一个变更/提案/需求"、"提 bug"、"归档变更"、"从现有代码生成规格"、"查知识库"时使用；也是命令 think-spec-init / proposal / apply / archive / status 的共享 CLI 与参考文档所在。
---

# Think Spec

结合 Kiro 的三阶段流程（需求 → 设计 → 任务）与 OpenSpec 的规格结构（主规格 / 增量 / 归档）。
原则：**先想清楚再写代码，规格是真相，代码是规格的实现。**

## 三个系统各管一件事

```
AI 会话（CodeBuddy）
 ├─ think-spec skills ──► 本地 .think-spec/        精确的需求真相（EARS + 场景 + 增量）
 ├─ tpad MCP        ──► think-tpad 项目            requirement / bug 工作项 + 状态流转（人和进度）
 └─ docshare MCP    ──► doc-share 项目知识库        主规格 / 变更记录 / 约定（沉淀与检索）
```

本地是真相；think-tpad 的 requirement 描述是**只读镜像**（改需求必须走 `think-spec-proposal`）；doc-share 是归档后的沉淀。
工具契约、字段映射、状态流转规则全部在 `references/integrations.md`，各命令 skill 只引用不重复。

## 目录约定

目标项目根目录下的 `.think-spec/`：

```
.think-spec/
├── config.yaml          # 流程开关 + 项目绑定(tpad/docshare ID) + links(变更↔工作项↔文档)
├── steering/            # 项目长期约定（每次都读）
│   ├── product.md       #   给谁用、解决什么、不做什么
│   ├── tech.md          #   技术栈、编码/测试约定
│   └── structure.md     #   目录组织、新代码放哪
├── specs/               # 主规格：当前系统"实际如此"的真相
│   └── <capability>/spec.md
└── changes/             # 进行中的变更
    ├── <change-name>/
    │   ├── proposal.md  #   为什么做 + 需求(EARS) + 验收标准
    │   ├── design.md    #   方案、接口变更、风险
    │   ├── tasks.md     #   任务清单，每项引用需求名
    │   └── specs/<capability>/spec.md   # 增量：ADDED/MODIFIED/REMOVED
    └── archive/         # 已完成变更，按日期归档
```

CLI：`python -X utf8 <skill_dir>/scripts/spec_cli.py <cmd>`（`<skill_dir>` 为本 SKILL.md 所在目录；`-X utf8` 避免 Windows GBK 控制台输出问题）。
命令：`init`、`new <change>`、`list`、`status [change]`、`validate <change>`、`sync <change>`、`archive <change>`、`check [capability]`、`export <change>`、`export-spec <capability>`、`pending [--json]`、`link <links路径> <doc>`。

## 命令（斜杠命令形式）

本 skill 是总览与共享资源，具体操作由下列同目录下的命令 skill 承担（与 OpenSpec 的命令一一对应）：

| 命令 | 对应 OpenSpec | 做什么 | 外部动作 |
|---|---|---|---|
| `think-spec-init` | `/openspec:init` | 创建 `.think-spec/`，绑定 think-tpad 项目与 doc-share 知识库，提炼 steering，存量项目反推主规格 | 查/建知识库，复用或补建 4 个全局分类，发布 steering |
| `think-spec-proposal` | `/openspec:proposal` | 三阶段：需求 → 设计 → 任务，每阶段等用户确认 | 建/更新 requirement 或 bug，流转"确认" |
| `think-spec-apply` | `/openspec:apply` | 按 tasks.md 逐项实现并勾选 | 流转"开发中" |
| `think-spec-archive` | `/openspec:archive` | 校验 → 勾选验收标准 → sync 合并 → 归档 | 流转"完成"，推主规格与变更记录到知识库 |
| `think-spec-status` | `/openspec:status` | 只读查看主规格与变更进度、绑定完整性、待补推文档 | 只读 |

命令 skill 通过 `../think-spec/` 引用本目录，因此它们必须与本 skill 放在同一个 skills 目录下（用户级或项目级均可）。
当用户用自然语言而非命令表达意图时，按下表自动分流到对应命令 skill 的流程执行。

## 工作流决策

| 用户意图 | 执行的命令 skill |
|---|---|
| 项目没有 `.think-spec/` | `think-spec-init` |
| 有代码但 `specs/` 为空 | `think-spec-init`（存量生成） |
| 新功能 / 改需求 / 删功能 / 修 bug（有行为变化） | `think-spec-proposal`，确认后再 `think-spec-apply` |
| "实现/继续 <change>" | `think-spec-apply` |
| "完成/收尾/归档 <change>" | `think-spec-archive` |
| 只问规格内容、进度，或"知识库里怎么规定的" | `think-spec-status` |

无行为变化的改动（纯重构、格式化、typo）不建变更，直接做。
各命令的详细步骤以对应命令 skill 的 SKILL.md 为准，本文件不重复维护。

## 变更名前缀决定类型

| 前缀 | 含义 | think-tpad 工作项 | doc-share 分类 |
|---|---|---|---|
| `add-*` | 新功能 | requirement | 变更记录 |
| `change-*` | 调整需求 | 更新原 requirement | 变更记录 |
| `remove-*` | 删除功能 | 原 requirement 流转"已取消/关闭" | 变更记录 |
| `fix-*` | 修 bug | bug | Bug 修复 |

## 执行顺序一览

```
think-spec-init ──► think-spec-proposal ──► think-spec-apply ──► think-spec-archive
   (一次)            需求→设计→任务         逐项实现并勾选        校验→合并→归档→推送
                    建 requirement/bug       流转开发中           流转完成 + 知识库
                              think-spec-status 随时可查
```

典型对话：`@command://think-spec-proposal 支持邮箱登录` → 每阶段确认 → `@command://think-spec-apply add-email-login` → `@command://think-spec-archive add-email-login`。

## 硬性规则

- 不在主规格里直接写"应该如此"的内容；改动主规格只能通过 `sync`。
- 不跳过阶段确认；不在用户确认前写实现代码。
- MODIFIED 必须整段重写需求，不能只写差异。
- 需求名在 capability 内唯一；改名 = REMOVED + ADDED。
- 删除需求必须写 `**Reason**` 和 `**Migration**`。
- 任何外部写操作（think-tpad / doc-share）之前先查 `config.yaml` 的 `links`，有 ID 就 update；写完把 ID 写回。
- 状态流转前必须 `tpad_get_work_item`，只按返回的 `transitions[]` 流转；目标状态查 `project.tpad_states`，不按关键词猜，不覆盖人设的挂起/取消/关闭状态。
- 外部推送失败不阻塞本地流程：缺 ID 的对象由 `status` / `pending` 自动列为"待补推"，用 `pending --json` + `link` 补推，不手工记录。

## 参考资料

- `references/spec-format.md`：EARS、场景、增量标记、完整示例。
- `references/steering.md`：steering 文件的职责与写法。
- `references/brownfield.md`：从现有代码反推主规格的步骤。
- `references/integrations.md`：tpad / docshare 两个 MCP 的工具、字段映射、流转与推送规则。
- `assets/steering/*.md`、`assets/change/*.md`、`assets/config.yaml`：`init` / `new` 使用的模板。
