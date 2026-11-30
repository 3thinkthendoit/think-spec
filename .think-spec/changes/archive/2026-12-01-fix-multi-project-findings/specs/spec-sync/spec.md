## MODIFIED Requirements

### Requirement: 合并前校验
系统应在 `sync` 前运行完整校验；有错误时逐条打印并以"校验失败，未合并"退出。合并后若任一 ADDED / MODIFIED 需求没有 `#### Scenario:`（整块替换会丢掉原有场景），逐条打印并以"拒绝合并"退出，不写任何文件。带 `--force` 时两项检查都跳过。合并成功后对"某 capability 已没有任何需求"与"Purpose 仍是 `(待补充)`"各打印一条提示，不阻止。

#### Scenario: 有错误
- **WHEN** 增量里 MODIFIED 了不存在的需求
- **THEN** 打印该错误并退出，主规格不变

#### Scenario: 强制合并
- **WHEN** 运行 `sync <change> --force`
- **THEN** 不因校验错误或无场景中止，按增量合并

#### Scenario: 合并会产生无场景需求
- **WHEN** MODIFIED 的需求块没有写场景
- **THEN** 打印"合并后没有任何 '#### Scenario:'"与"拒绝合并"，主规格与变更目录都不变

#### Scenario: 新 capability 的 Purpose 占位
- **WHEN** 归档新建了 `auth` 主规格，Purpose 仍是 `(待补充)`
- **THEN** 合并成功后提示补一句话说明

#### Scenario: REMOVED 清空整个 capability
- **WHEN** REMOVED 删掉了 `notify` 的全部需求
- **THEN** 合并成功后提示"notify 已没有任何需求；若整个能力已下线，请删除 specs/notify/"
