## ADDED Requirements

### Requirement: 空值的读取
系统应把没有子块的空叶子键（如 `name:` 或 `docshare_project_id:   # 注释`）读成空字符串；`project`、`links`、`changes`、`specs`、`steering`、`docshare_categories`、`tpad_states` 这些分组键为空时仍读成空字典。

#### Scenario: 空叶子键
- **WHEN** 配置里有 `docshare_project_id:   # doc-share 项目 ID`，其下没有缩进更深的行
- **THEN** 读出 `""`，调用方可以直接用真假判断"是否已绑定"

#### Scenario: 空分组键
- **WHEN** 配置里有 `tpad_states: {}` 或 `docshare_categories:` 且无子块
- **THEN** 读出空字典，调用方仍可遍历或往里写
