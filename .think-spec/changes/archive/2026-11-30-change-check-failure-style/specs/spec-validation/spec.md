# spec-validation 增量: change-check-failure-style

## MODIFIED Requirements

### Requirement: 校验主规格格式
系统应在 `check [capability]` 中对每个主规格检查每条需求块至少含一个 `#### Scenario:`；文件不存在或需求无场景都计为失败，并统一以 `[x]` 前缀逐条输出（与 `status` 中"错误用 `[x]`、警告用 `!`"的约定一致）；有失败时退出码 1；不带参数时检查全部 capability。

#### Scenario: 需求没有场景
- **WHEN** `auth` 的某条需求下没有 `#### Scenario:`
- **THEN** 输出 `  [x] auth / <需求名>: 没有场景` 并以退出码 1 结束

#### Scenario: 主规格文件不存在
- **WHEN** 运行 `check no-such-cap`
- **THEN** 输出 `  [x] no-such-cap: 主规格文件不存在 (...)` 并以退出码 1 结束

#### Scenario: 多个失败项
- **WHEN** 同一个 capability 有两条需求没有场景
- **THEN** 逐条输出两行 `[x]`，该 capability 仍输出 `auth: N 条需求`

#### Scenario: 全部通过
- **WHEN** 所有需求都有场景
- **THEN** 每个 capability 输出 `<cap>: N 条需求`，没有任何 `[x]` 或 `!` 行，退出码 0
