---
name: think-spec-proposal
description: 为一个新功能 / 需求调整 / 功能删除 / bug 修复走"需求 → 设计 → 任务"三阶段，生成 proposal.md、design.md、tasks.md 与规格增量；需求确认后把 requirement 或 bug 镜像到 think-tpad 并流转"确认"。每阶段等用户确认后才进入下一阶段。当用户显式调用此命令，或说"新建变更 / 写提案 / 写需求 / 提 bug / 先出方案"时使用。
---

# think-spec proposal

参数：命令后附带的文字即变更描述（如"支持邮箱登录"、"上传大文件超时"）。为空时先问用户要做什么，不要猜。

共享资源：`$TS` = 本 SKILL.md 所在目录的兄弟目录 `../think-spec/`
- CLI：`$TS/scripts/spec_cli.py`
- 参考：`$TS/references/spec-format.md`（EARS、场景、增量标记）、`$TS/references/integrations.md`（tpad/docshare 工具与规则）

## 前置

1. 当前目录没有 `.think-spec/` → 先执行 `think-spec-init` 的流程。
2. 读 `config.yaml`：`project.tpad_project_id` 缺失 → 提示用户绑定（`think-spec-init` 第 3 步），本次变更仍可继续，但不会镜像到 think-tpad。
3. 读 `steering/*.md` 全部内容；读与本次变更相关的 `specs/<capability>/spec.md`。
4. 按描述类型选前缀：新功能 `add-`、调整需求 `change-`、删除功能 `remove-`、修 bug `fix-`；变更名用 kebab-case 动词短语。目录 `changes/<change>/` 不存在才运行 `python -X utf8 $TS/scripts/spec_cli.py new <change>`；已存在说明是续写（上次停在某一阶段），不要重新生成骨架，直接从对应阶段继续。
5. 运行 `python -X utf8 $TS/scripts/spec_cli.py list` 了解现有 capability 与进行中的变更。
6. 续写时先运行 `python -X utf8 $TS/scripts/spec_cli.py plan <change> --action work-item`：`action` 为 `tpad_update_work_item` 说明 `links.changes.<change>.work_item` 已存在，`tpad_get_work_item` 核对描述含 `mirror_marker`；没有 → 有人在界面上改过，把差异给用户后再继续。

## 阶段 1：需求

写 `changes/<change>/proposal.md` 与 `changes/<change>/specs/<capability>/spec.md` 增量：

- 需求用 EARS 句式，每条配验收标准；增量里每条需求至少一个 `#### Scenario:`。
- 对照主规格判断 ADDED / MODIFIED / REMOVED；MODIFIED 整段重写；REMOVED 必须写 `**Reason**` 与 `**Migration**`。
- `fix-*`：增量至少一条 MODIFIED 补正确场景，或 ADDED 写明正确行为；proposal 的"为什么"写现象与复现条件。
- `remove-*`：增量全部是 REMOVED。
- 需求不明确处用提问澄清；有互斥方案时列出 2–3 个及取舍，让用户选。
- 需求跨多个 capability 时，每个 capability 一个增量文件。

写完运行 `python -X utf8 $TS/scripts/spec_cli.py validate <change>`，修复错误后**停止，等用户确认需求**。

### 用户确认需求后：镜像到 think-tpad

运行 `python -X utf8 $TS/scripts/spec_cli.py plan <change> --action work-item`，用它的输出：`description` 只填标注「AI 补」的句子（摘要 / 现象），其余小节不改；`type`、`descriptionFormat`、`assigneeId` / `verifierId`、`idempotencyKey`、`search_query`（查重用的 `q`）、`mirror_marker` 全部原样使用，不自己拼。

**先查重，再创建**——下表里每一处"新建"（含 `change-*` / `remove-*` 的"找不到则新建"）都先走这三步，细则见 integrations.md「工作项查重与幂等」：

1. `links.changes.<change>.work_item` 已有（plan 的 `existing_work_item` 非空）→ 复用，不创建。
2. 否则 `tpad_list_work_items`，`q` 传 plan 的 `search_query`。命中项里标题以 `<change>` 开头、描述含 `mirror_marker` 的，是上次已建成但没写回 `links` 的镜像 → 用 `spec_cli.py link` 补写后复用，不创建。命中多条 → 保留 ID 最小的，其余列给用户在界面删除（MCP 没有删除工具）。
3. 确认没有才 `tpad_create_work_item`，参数照 plan。

| 前缀 | 动作 |
|---|---|
| `add-*` | `tpad_create_work_item` 建 `requirement` |
| `change-*` | 找到原 requirement（`tpad_list_work_items` 按需求名/关键字）→ 先 `tpad_get_work_item` 取 `version`，再 `tpad_update_work_item`（更新必须带 `version`）；找不到则新建 |
| `remove-*` | 找到原 requirement → 更新描述追加删除原因与迁移方式；找不到则新建一条。**把该工作项 ID 写入 `links`**，归档时要把它流转到"已取消" |
| `fix-*` | `tpad_create_work_item` 建 `bug`，描述写现象 / 期望行为 / 规格路径 |

所有情形都用 `python -X utf8 $TS/scripts/spec_cli.py link changes.<change> <工作项ID> --field work_item` 写入工作项 ID，不手改 `config.yaml`。建 requirement / bug 时 body 带 `descriptionFormat: "markdown"`（plan 已给出）。第 3 步确认要创建时，重新运行一次 `plan <change> --action work-item --mark`：它把这次创建登记到 `.think-spec/.pending_ops.json`，`link` 写回时自动清除；创建失败放弃时运行 `plan <change> --clear`。只做查询/检查时不要加 `--mark`，否则放弃后 `status` 会一直误报未完成操作。
建工作项时若 `project.tpad_user_id` 存在，`assigneeId` 与 `verifierId` 都设为它（后续 `ready → in_progress`、`in_progress → ready_for_test` 要求操作者 = 负责人 / 验证人）。然后 `tpad_get_work_item` 读 `transitions[]`，目标状态取 `project.tpad_states.confirmed`（没配置才按 integrations.md「状态流转规则」的关键词表匹配：评审 / 确认 / 已计划 / 待开发），确认在 `allowed` 里再流转；当前为挂起 / 取消 / 关闭状态则不流转并告知用户。
MCP 调用失败不阻塞：记录到 proposal 末尾"外部同步"小节，继续阶段 2。创建调用被取消 / 超时 / 报错、结果未知时是例外：**不要立刻重发**，先回到上面第 2 步查重，确认服务端没建成再重试；返回 `IDEMPOTENCY_CONFLICT` 同样先查重，确实没有镜像才不带 `idempotencyKey` 重发一次。

## 阶段 2：设计（仅在用户确认需求后）

写 `design.md`：方案、新代码放在哪（遵循 `steering/structure.md`）、数据/接口变更、对主规格的影响（与增量一致）、风险。小变更可精简但不得跳过。
有工作项时 `tpad_create_comment` 追加 3–5 行设计摘要 + 仓库路径。
**停止，等用户确认设计**。

## 阶段 3：任务（仅在用户确认设计后）

写 `tasks.md`：按 准备 → 实现 → 测试 → 文档 排序；每项下方 `- **Requirements**: <需求名>`，只引用增量中存在的名字；标注要改的具体文件路径。
运行 `validate <change>` 必须通过。有工作项时评论追加任务数与关键路径。
**停止，等用户确认后提示用 `think-spec-apply` 实现**。

## 规则

- 用户在任一阶段提出修改：改完重新 `validate`，若工作项已存在则先 `tpad_get_work_item` 取 `version` 再 `tpad_update_work_item` 更新镜像，再次停下确认，不跳到下一阶段。
- 不写任何实现代码；不在确认前进入下一阶段。
- 需求名在 capability 内唯一，一旦确定不要改名。
- 不用 `overrideActor`；任何流转以 `tpad_get_work_item` 返回的 `transitions[]` 为准，不凭记忆写 `to`；终态回退的 `reopen` 由工具自动处理。
