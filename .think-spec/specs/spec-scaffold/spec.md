# spec-scaffold

## Purpose

在项目里创建 `.think-spec/` 规格目录，并为每次变更加载标准的三阶段骨架（proposal / design / tasks），让后续所有命令有确定的落点。

## Requirements

### Requirement: 定位规格根目录
系统应从当前工作目录向上逐级查找最近的 `.think-spec` 目录作为规格根；所有需要根目录的命令在找不到时退出并提示先运行 init。

#### Scenario: 当前目录就是项目根
- **WHEN** 在含 `.think-spec/` 的目录下运行任意命令
- **THEN** 以该目录为根执行命令

#### Scenario: 在子目录下运行
- **WHEN** 在项目根下 `src/x/` 这种子目录运行命令
- **THEN** 仍能定位到项目根的 `.think-spec`，相对路径以它为基准

#### Scenario: 不在任何规格目录下
- **WHEN** 当前目录及其所有上级都没有 `.think-spec`
- **THEN** 命令退出并提示"未找到 .think-spec 目录，请先运行 init"

### Requirement: 初始化规格目录
系统应在当前工作目录创建 `.think-spec/`，包含 `steering/`（产品、技术、结构三份模板）、`specs/`、`changes/archive/` 与模板 `config.yaml`。

#### Scenario: 首次初始化
- **WHEN** 当前目录没有 `.think-spec` 且上级目录也没有
- **THEN** 创建上述目录与模板文件，并提示下一步填写 steering、存量项目可生成主规格

#### Scenario: 目录已存在
- **WHEN** 当前目录已有 `.think-spec`
- **THEN** 退出并提示"已存在"，不改动任何文件

#### Scenario: 上级目录已有规格目录
- **WHEN** 当前目录没有 `.think-spec`，但某个上级目录有
- **THEN** 拒绝创建并提示上级目录路径，避免嵌套

### Requirement: 创建变更骨架
系统应在 `changes/<name>/` 下按模板生成 `proposal.md`、`design.md`、`tasks.md`，并把模板里的 `{{change}}` 替换为变更名。

#### Scenario: 合法变更名
- **WHEN** 运行 `new add-email-login`
- **THEN** 创建 `changes/add-email-login/` 及三个文件，并提示按 需求 → 设计 → 任务 顺序填写、每步与用户确认

#### Scenario: 非法变更名
- **WHEN** 变更名含大写字母、中文、路径分隔符或 `../` 之类的前缀
- **THEN** 退出并提示只能用小写字母、数字、`-`、`_` 且以字母或数字开头，不创建任何文件

#### Scenario: 变更已存在
- **WHEN** 运行 `new <name>` 时 `changes/<name>/` 已存在
- **THEN** 退出并提示"变更已存在"，不覆盖已有内容

### Requirement: 变更目录解析
系统应在校验、合并、归档等命令中把变更名解析为 `changes/<name>`，不存在时退出提示。

#### Scenario: 变更不存在
- **WHEN** 运行 `validate no-such-change`
- **THEN** 退出并提示"变更不存在"及其路径
