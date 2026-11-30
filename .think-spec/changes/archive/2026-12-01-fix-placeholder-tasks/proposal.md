# 修复：模板占位任务被当作真任务校验

## Why

`new` 创建变更时，`tasks.md` 模板里有 4 条只有编号、没有标题也没有引用的任务（`- [ ] 1.1`）。`validate` / `status` 把它们当成真任务，各发一条"没有引用任何需求"的警告，新建的变更一上来就是 1 错 4 警告，把真正需要关注的问题淹没掉。

## What Changes

- `parse_tasks` 把"去掉编号后标题为空且没有引用"的任务视为占位，不计入任务列表。
- `tasks.md` 存在但没有任何已填写的任务时，错误文案改为提示"补上标题并引用需求"，而不是说格式不对。
- 影响：`validate`、`status` 的任务计数与警告；不影响归档合并。

## Capabilities

- `spec-validation`（MODIFIED：校验任务引用）

## Impact

仅 `spec_cli.py` 的 `parse_tasks` 与一处错误文案；回归用例 `tests/test_cli.py::TestValidate::test_template_placeholder_tasks_are_silent`。
