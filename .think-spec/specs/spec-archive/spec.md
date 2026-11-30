# spec-archive

## Purpose

变更完成后把它移出进行中列表、按日期归档，并保证归档前主规格已经同步——顺序错了会把变更卡死。

## Requirements

### Requirement: 归档前任务检查
系统应在 `archive` 时解析任务列表；存在未完成任务且未带 `--force` 时拒绝归档。

#### Scenario: 有未完成任务
- **WHEN** `tasks.md` 还有 `[ ]` 项且未加 `--force`
- **THEN** 退出并提示"仍有未完成任务，拒绝归档（可加 --force）"，目录不动

#### Scenario: 强制归档
- **WHEN** 有未完成任务但带 `--force`
- **THEN** 跳过任务检查继续归档

### Requirement: 归档目标先于合并检查
系统应在同步主规格之前检查是否已有同名的归档变更（`changes/archive/YYYY-MM-DD-<change>`，任意日期）；已有则退出并建议改名，不做 sync。`new` 在创建阶段就做同样的检查，避免任务写完才在归档时失败、也避免 `links` 按变更名串号。

#### Scenario: 已有同名归档
- **WHEN** 此前已归档过同名变更（无论哪一天）
- **THEN** `archive` 退出并提示"已有同名的归档变更"与改名建议，主规格不会被重复合并

#### Scenario: new 遇到同名归档
- **WHEN** 运行 `new add-login`，而归档里已有 `add-login`
- **THEN** 拒绝创建并建议换名（如 `add-login-2`）

#### Scenario: 目标不存在
- **WHEN** 目标目录不存在
- **THEN** 创建 `archive/` 目录（如缺失），继续后续步骤

### Requirement: 归档执行
系统应先对变更执行 sync（含校验与 `--force` 语义），sync 成功后把变更目录整体移动到归档目标；sync 失败退出时变更目录保持原位。

#### Scenario: 正常归档
- **WHEN** 任务全部完成、目标不存在、sync 成功
- **THEN** `changes/<change>/` 移动为 `changes/archive/<日期>-<change>/`，输出"已归档到 ..."

#### Scenario: sync 失败
- **WHEN** 增量校验有错误且未加 `--force`
- **THEN** sync 退出，变更目录留在 `changes/` 下，不产生归档目录
