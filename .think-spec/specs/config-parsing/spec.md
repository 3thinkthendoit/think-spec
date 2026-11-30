# config-parsing

## Purpose

不引入 YAML 依赖，用几十行代码把 `config.yaml` 的 `project` / `links` 两段读成嵌套字典，供导出与绑定逻辑使用。

## Requirements

### Requirement: 按缩进读取嵌套映射
系统应按缩进层级把 `key: value` 组装成任意深度的嵌套字典；值为空的键作为空字典节点，其下更深层级的键按缩进挂到对应父节点。

#### Scenario: 三层嵌套
- **WHEN** 配置里 `project.docshare_categories.spec: 10`
- **THEN** 读出 `cfg["project"]["docshare_categories"]["spec"] == "10"`

#### Scenario: 兄弟节点
- **WHEN** 同一缩进下依次出现多个空节点键
- **THEN** 每个键各自成为独立子字典，互不混入

### Requirement: 标量清洗
系统应去掉值后的行内注释（` #` 及之后）与成对引号；值为 `{}`、`[]`、仅注释或空时视为空字符串；所有标量以字符串返回，不做类型转换。

#### Scenario: 带注释的值
- **WHEN** 行为 `name: A  # 项目名`
- **THEN** 读出 `"A"`

#### Scenario: 带注释的引号值
- **WHEN** 行为 `name: "A"  # x`
- **THEN** 读出 `"A"`，引号与注释都被去掉

#### Scenario: 空映射
- **WHEN** 行为 `changes: {}`
- **THEN** 该键为空字典，后续缩进行可挂在其下

### Requirement: 行内映射
系统应把 `{k: v, n: {m: x}}` 形式的值递归解析为字典，逗号只在花括号深度 0 处切分，内部值同样经过标量清洗；没有冒号的片段忽略。

#### Scenario: 两层行内映射
- **WHEN** 行为 `steering: {product: {doc: 76}, tech: {doc: 77}}`
- **THEN** 读出两个子字典，各含 `doc`

#### Scenario: 值里带逗号
- **WHEN** 行内映射的某个值内含花括号包裹的逗号
- **THEN** 不在深度大于 0 处误切分

#### Scenario: 行内映射后跟尾注释
- **WHEN** 行为 `changes: {}   # 例: add-login: {work_item: 351}` 或 `steering: {product: {doc: 76}}   # 约定文档`
- **THEN** 分别读出空字典与 `{product: {doc: 76}}`，注释不进入键值

### Requirement: 忽略注释与空行
系统应跳过整行注释（`#` 开头）与空行，它们不影响缩进栈。

#### Scenario: 注释穿插
- **WHEN** 配置里每行之间夹着说明注释
- **THEN** 解析结果与去掉注释后完全一致

### Requirement: 空值的读取
系统应把没有子块的空叶子键（如 `name:` 或 `docshare_project_id:   # 注释`）读成空字符串；`project`、`links`、`changes`、`specs`、`steering`、`docshare_categories`、`tpad_states` 这些分组键为空时仍读成空字典。

#### Scenario: 空叶子键
- **WHEN** 配置里有 `docshare_project_id:   # doc-share 项目 ID`，其下没有缩进更深的行
- **THEN** 读出 `""`，调用方可以直接用真假判断"是否已绑定"

#### Scenario: 空分组键
- **WHEN** 配置里有 `tpad_states: {}` 或 `docshare_categories:` 且无子块
- **THEN** 读出空字典，调用方仍可遍历或往里写

