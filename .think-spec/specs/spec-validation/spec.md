# spec-validation

## Purpose

在合并和归档之前把"写错格式"挡在门外：增量小节、需求块、任务引用、主规格结构都要过一遍，错误阻止合并，警告只提示。

## Requirements

### Requirement: 校验变更文件结构
系统应在 `validate` 中要求变更目录存在 `proposal.md`、`tasks.md` 与至少一个 `specs/<capability>/spec.md` 增量文件，缺失记为错误；`design.md` 缺失只记警告。

#### Scenario: 缺少任务文件
- **WHEN** 变更目录没有 `tasks.md`
- **THEN** 报错"缺少 tasks.md"，退出码 1

#### Scenario: 小变更没有设计文档
- **WHEN** 变更目录没有 `design.md`
- **THEN** 记警告"缺少 design.md（小变更可忽略）"，不影响通过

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

### Requirement: 校验任务引用
系统应解析 `tasks.md` 中 `- [ ] 1.1 ...` 形式的任务及其下方的 `- **Requirements**: a, b`：没有任何任务行记为错误；任务未引用任何需求记警告；引用的需求名不在任何增量中记错误。只有编号、标题与引用都为空的任务（`new` 模板里的占位）不计入任务，既不计数也不告警。

#### Scenario: 任务引用了不存在的需求
- **WHEN** 某任务写了 `- **Requirements**: 邮箱登录`，但增量里没有这条需求
- **THEN** 报错"任务 '...' 引用的需求 '邮箱登录' 不在任何增量中"

#### Scenario: 任务没有引用需求
- **WHEN** 某任务写了标题（如 `- [ ] 1.1 实现登录`）但下方没有 `Requirements` 行
- **THEN** 记警告"没有引用任何需求"，可通过校验

#### Scenario: 引用分隔符
- **WHEN** 引用行用中文逗号或英文逗号分隔多个需求名
- **THEN** 两者都能正确拆分并逐个核对

#### Scenario: 模板占位任务不告警
- **WHEN** `tasks.md` 是 `new` 生成的模板原样（4 条只有编号的任务，引用行为空）
- **THEN** 不出现任何"没有引用任何需求"警告，`status` 显示任务进度 0/0，`validate` 只报一条"没有任何已填写的任务"的错误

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

### Requirement: 校验结果输出
系统应在 `validate` 中先打印全部警告再打印全部错误，有错误时退出码 1 并不输出"校验通过"；无错误时打印"校验通过"。

#### Scenario: 通过
- **WHEN** 没有错误（可有警告）
- **THEN** 警告逐条打印后输出"校验通过"，退出码 0
