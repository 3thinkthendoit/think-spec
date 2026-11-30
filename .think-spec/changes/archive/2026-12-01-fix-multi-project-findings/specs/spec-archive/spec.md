## MODIFIED Requirements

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
