## MODIFIED Requirements

### Requirement: 校验增量小节
系统应要求每个增量文件含 `## ADDED|MODIFIED|REMOVED Requirements` 小节，且小节下至少有一条 `### Requirement:`；位于这些小节之外的 `### Requirement:` 记为错误并说明会被忽略；同一 (capability, 需求名) 在增量中重复出现记为错误。小节标题区分大小写，报错文案须点明这一点。

#### Scenario: 没有小节标题
- **WHEN** 增量文件只有 `### Requirement:` 而没有 `## ADDED Requirements`
- **THEN** 报错"没有 '## ADDED/MODIFIED/REMOVED Requirements' 小节"，并提示标题区分大小写

#### Scenario: 需求写在小节之外
- **WHEN** 两条需求中有一条位于非增量标题（如 `## 背景`）之下
- **THEN** 报错"有 1 条需求位于 ADDED/MODIFIED/REMOVED 小节之外，会被忽略"

#### Scenario: 小节下没有需求
- **WHEN** 增量文件只有 `## ADDED Requirements` 标题而没有任何需求块
- **THEN** 报错"增量小节下没有任何 '### Requirement:'"，不会显示"校验通过"

### Requirement: 校验需求块
系统应按小节类型检查每条需求：ADDED / MODIFIED 没有任何 `#### Scenario:` 记警告；REMOVED 缺 `**Reason**` 或 `**Migration**` 记错误；ADDED 的需求在主规格中已存在且内容不同，提示改为 MODIFIED；MODIFIED 的需求在主规格中不存在，记错误；REMOVED 的需求在主规格中不存在只记警告（可能已 sync）；其他进行中的变更也触碰同一 (capability, 需求名) 时记警告并点名对方变更，提示后归档的会整块覆盖先归档的。

#### Scenario: 删除需求没写迁移方式
- **WHEN** REMOVED 小节的需求块只有 `**Reason**`
- **THEN** 报错"REMOVED 缺少 '**Migration**'"

#### Scenario: 用 ADDED 改了已有需求
- **WHEN** ADDED 的需求名在主规格已存在且正文不同
- **THEN** 报错"ADDED 但主规格中已存在且内容不同，应改为 MODIFIED"

#### Scenario: MODIFIED 拼错需求名
- **WHEN** MODIFIED 的需求名在主规格中不存在
- **THEN** 报错"MODIFIED 但主规格中不存在，请检查需求名拼写"

#### Scenario: 已 sync 过的 REMOVED
- **WHEN** REMOVED 的需求在主规格中已不存在
- **THEN** 只记警告，不阻止归档

#### Scenario: 并行变更改同一条需求
- **WHEN** 进行中的 `change-1` 与 `change-2` 都 MODIFIED 了 `order / 下单`
- **THEN** 两个变更的 `validate` 各自警告"进行中的变更 '<对方>' 也在修改它"，不阻止通过；触碰不同需求的变更没有该警告
