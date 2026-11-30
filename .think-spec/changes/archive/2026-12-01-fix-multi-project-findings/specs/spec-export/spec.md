## MODIFIED Requirements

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
