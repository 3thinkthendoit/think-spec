# change-query

## Purpose

让用户一眼看到"有哪些主规格、有哪些进行中的变更、任务进度如何、校验有没有问题"。

## Requirements

### Requirement: 列出主规格与进行中变更
系统应在 `list` 中先列出 `specs/` 下每个 capability 目录及其需求条数，再列出 `changes/` 下除 `archive` 外的每个变更目录及其任务完成数；两类为空时分别显示"(空)"。

#### Scenario: 有主规格和变更
- **WHEN** `specs/` 下有 `auth`（3 条需求）、`changes/` 下有 `add-email-login`（2/5 任务完成）
- **THEN** 输出 `auth  (3 条需求)` 与 `add-email-login  任务 2/5`

#### Scenario: 刚初始化
- **WHEN** `specs/` 与 `changes/` 都为空
- **THEN** 两段各显示"(空)"，不报错

### Requirement: 查看变更状态
系统应在 `status [change]` 中对每个变更输出任务完成数 / 总数、校验错误与警告数，并逐条列出错误（`[x]`）与警告（`!`）；不带参数时遍历全部进行中变更，没有变更时提示"没有进行中的变更"。

#### Scenario: 查看单个变更
- **WHEN** 运行 `status add-email-login`，该变更 1 错误 2 警告
- **THEN** 第一行 `[add-email-login] 任务 2/5  校验: 1 错误, 2 警告`，随后逐条列出

#### Scenario: 没有进行中变更
- **WHEN** 运行 `status` 而 `changes/` 下只有 `archive/`
- **THEN** 输出"没有进行中的变更"，正常退出

#### Scenario: 指定的变更不存在
- **WHEN** 运行 `status no-such-change`
- **THEN** 退出并提示"变更不存在"
