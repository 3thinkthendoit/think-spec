# spec-export

## Purpose

把变更或主规格导成一篇干净的 Markdown（去掉模板说明和重复标题），直接可推到知识库。

## Requirements

### Requirement: 定位变更
系统应在 `export` 时优先取进行中的 `changes/<change>`；不存在时在 `changes/archive/` 中按 `YYYY-MM-DD-<change>` 整体精确匹配并返回归档日期；都没有则退出。

#### Scenario: 进行中变更
- **WHEN** `changes/add-email-login/` 存在
- **THEN** 导出它，元信息显示"状态: 进行中"

#### Scenario: 已归档变更
- **WHEN** 只有 `changes/archive/2026-01-01-add-email-login/`
- **THEN** 导出它，元信息显示"归档日期: 2026-01-01"

#### Scenario: 后缀相同的不同变更
- **WHEN** 运行 `export login`，归档里只有 `2026-01-01-add-login`
- **THEN** 视为不存在并退出，不误匹配

### Requirement: 导出变更文档
系统应输出 `# 变更: <name>`，随后一行引用块元信息：类型（由变更名前缀决定）、项目名（`config.yaml` 有 `project.name` 时）、归档日期或"状态: 进行中"；正文依次为 `## 提案`、`## 设计`（有实际内容时）、`## 任务`、每个增量一个 `## 规格增量: <cap>`；已归档变更追加涉及的每个 capability 的 `## 合并后的主规格: <cap>`（主规格非空时）。

#### Scenario: 进行中的完整变更
- **WHEN** proposal / design / tasks 都已填写，含 `auth` 增量
- **THEN** 输出 提案 / 设计 / 任务 / 规格增量: auth 四节，设计中的模板注释不出现在输出里

#### Scenario: 已归档变更
- **WHEN** 变更已归档且 `specs/auth/spec.md` 非空
- **THEN** 末尾追加 `## 合并后的主规格: auth`，其自身的 H1 被去掉

### Requirement: 未填写内容的处理
系统应把去掉 HTML 注释与脚手架行（标题、空勾选框、仅编号的勾选框、纯加粗标签）后无实际内容的文件视为未填写：`proposal.md` / `tasks.md` 输出"(未填写)"，`design.md` 整节省略。

#### Scenario: 刚 new 出来的变更
- **WHEN** 三个文件都是模板原文
- **THEN** `## 提案` 与 `## 任务` 下只有"(未填写)"，没有 `## 设计` 节，也没有 `<!--`

### Requirement: 导出主规格文档
系统应在 `export-spec <cap>` 时输出 `# 规格: <cap>`，元信息含项目名（如有）与需求条数，正文为去掉首个 H1 与 HTML 注释的主规格；主规格不存在时退出。

#### Scenario: 正常导出
- **WHEN** 运行 `export-spec auth`，该主规格有 3 条需求
- **THEN** 第一行 `# 规格: auth`，元信息含"需求: 3 条"，正文直接从 `## Purpose` 开始

#### Scenario: 不存在
- **WHEN** 运行 `export-spec no-such-cap`
- **THEN** 退出并提示"主规格不存在"

### Requirement: 变更类型推断
系统应按变更名前缀推断类型：`fix-` → Bug 修复，`add-` → 功能，`change-` → 调整，`remove-` → 删除，其余为"功能"。

#### Scenario: 前缀匹配
- **WHEN** 变更名为 `fix-login-timeout`
- **THEN** 类型显示"Bug 修复"

#### Scenario: 无已知前缀
- **WHEN** 变更名为 `refactor-parser`
- **THEN** 类型显示"功能"

### Requirement: 待补推清单与链接写回
系统应提供 `pending` 与 `link` 两个子命令支撑知识库的幂等补推。`pending` 列出知识库里应有、但 `links` 中对应条目没有 `doc` 的对象（有内容的 steering、有需求的主规格、每个已归档变更；进行中的变更不推），判定看 `doc` 而不是键是否存在；`project.docshare_project_id` 未绑定时说明"未绑定知识库"，`--json` 输出 `[]`；`--json` 永远输出合法 JSON，提示信息走 stderr，每项含 links 路径、标题、分类键、项目 ID、分类 ID（均为整数，缺失为 null）与可直接推送的正文。`link <路径> <ID> [--field doc|work_item]` 把 ID 写进 `links.<section>.<key>.<field>`，要求名称为小写字母/数字/`-`/`_`、目标对象存在、ID 为正整数，只改对应那一行并保留行尾注释、原换行符（LF/CRLF）与 BOM。`status` 不带变更名且已绑定知识库时在末尾附上待补推清单。

#### Scenario: 没有待补推
- **WHEN** 所有主规格、约定与已归档变更都已有文档 ID
- **THEN** `pending` 输出"知识库已同步：没有待补推的文档。"，`pending --json` 输出 `[]`

#### Scenario: 列出缺失的主规格
- **WHEN** `specs/` 下有 7 个主规格而 `links.specs` 只有 1 个 ID
- **THEN** `pending` 列出其余 6 篇，每行形如 `  ! [spec] 规格: <capability>  → links.specs.<capability>`

#### Scenario: 只有工作项没有文档
- **WHEN** `links.changes.add-login` 是 `{work_item: 6}`，该变更已归档
- **THEN** `pending` 仍把它列为待补推，写入 `doc` 后不再列出

#### Scenario: 未绑定知识库
- **WHEN** `project.docshare_project_id` 为空
- **THEN** `pending` 输出"未绑定知识库"，`pending --json` 的 stdout 为 `[]`，`status` 不附待补推清单

#### Scenario: JSON 带推送参数
- **WHEN** 运行 `pending --json`
- **THEN** 每项含 `link` / `title` / `category` / `project_id` / `category_id` / `content`，`project_id` 与 `category_id` 取自 `project` 段并输出为整数（配置里是字符串，直接传给开放 API 会 400）

#### Scenario: 写回已有映射
- **WHEN** 运行 `link changes.add-login 8801`，而该行是 `changes: {add-login: {work_item: 351}}   # 例`
- **THEN** 该行变为 `changes: {add-login: {work_item: 351, doc: 8801}}   # 例`，其他行不变，`load_config` 能读出新 ID

#### Scenario: 写工作项 ID
- **WHEN** 运行 `link changes.add-login 351 --field work_item`
- **THEN** 写入 `work_item: 351`，已有的 `doc` 保持不变

#### Scenario: 拒绝非法输入
- **WHEN** 名称含空格或大写、目标对象不存在、ID 为 0 或负数
- **THEN** 报错退出，`config.yaml` 不被改动

#### Scenario: 保持换行符
- **WHEN** `config.yaml` 是 CRLF 且带 BOM
- **THEN** 写回后仍全是 CRLF 且 BOM 保留

#### Scenario: 键不存在时插入
- **WHEN** `links.changes` 里没有该变更名
- **THEN** 在映射中追加 `<变更名>: {<field>: <id>}`；`links` 段里没有对应 section 时报错退出，不创建 section

