---
name: think-spec-apply
description: 按某个变更的 tasks.md 逐项实现代码，每完成一项勾一项，并对照需求场景自检。当用户显式调用此命令，或说"实现/开始做/继续 某个变更"时使用。
---

# think-spec apply

参数：变更名（如 `add-email-login`）。为空时运行 `list` 列出进行中的变更让用户选；只有一个时直接用它。

共享资源：`$TS` = 本 SKILL.md 所在目录的兄弟目录 `../think-spec/`
- CLI：`$TS/scripts/spec_cli.py`
- 参考：`$TS/references/integrations.md`（tpad 状态流转规则）

## 步骤

1. 运行 `python -X utf8 $TS/scripts/spec_cli.py status <change>`：
   - 有错误 → 先修复规格/任务文件（不是实现代码），再继续。
   - 任务全部已完成 → 报告并提示用 `think-spec-archive` 收尾。
2. **流转"开发中"**（仅第一次开始、且 `config.yaml` 的 `links.changes.<change>.work_item` 存在时）：`tpad_get_work_item` 读 `transitions[]`，目标状态取 `project.tpad_states.in_progress`（没配置才按 integrations.md「状态流转规则」的关键词表匹配：开发中 / 进行中 / 处理中 / 修复中），在 `allowed` 里才流转。报 `TRANSITION_ACTOR_MISMATCH` → `tpad_update_work_item`（body `{version, fields: {assigneeId: <tpad_user_id>, verifierId: <tpad_user_id>}}`，两个一起设，避免后面 `ready_for_test` 再卡在 `REQUIRED_FIELD_MISSING`）后重试一次。当前为挂起 / 取消 / 关闭等人工状态时不流转，报告并询问。失败不阻塞实现。
3. 读 `steering/*.md`、该变更的 `proposal.md`、`design.md`、`tasks.md`、`specs/*/spec.md` 增量，以及相关主规格。
4. 找到第一个未勾选的任务，按顺序实现：
   - 严格按 design.md 的方案与 `steering/structure.md` 的目录约定；只改任务标注的文件，不顺手重构。
   - 对照该任务引用需求的每一条 `#### Scenario:` 自检；项目有测试框架时必须补测试并运行。
   - 完成后立即把 `tasks.md` 中该行 `[ ]` 改为 `[x]`，再做下一项。
5. 遇到以下情况**停下来问用户**，不要自行决定：
   - 规格与现有代码冲突、或需要改动未在任务中列出的文件
   - 需要改需求名、增删需求、或改动 REMOVED/ADDED 的归类
6. 全部完成后运行 `status <change>`，汇报：完成/未完成任务数、校验结果、跑了哪些测试及结果。

## 规则

- 不要修改 `proposal.md` / `design.md` / 增量 文件，除非用户确认了变更；若修改，先 `validate`。
- 中途停止时报告做到哪个任务编号，便于下次继续。
- 不在此阶段执行 `sync` 或 `archive`。
