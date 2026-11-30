# spec-sync

## Purpose

把变更里的规格增量（ADDED / MODIFIED / REMOVED）确定地合并进主规格，且全程原子：要么全部写盘，要么一个都不写。

## Requirements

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

### Requirement: 合并 ADDED 需求
系统应把 ADDED 需求插入主规格 `## Requirements` 小节末尾（下一个 `##` 标题之前）；主规格为空时先生成含 `## Purpose`（待补充）与 `## Requirements` 的头；主规格没有 `## Requirements` 小节时在末尾追加该小节；同名需求已存在且内容一致则跳过，内容不同则报错。

#### Scenario: 主规格为空
- **WHEN** `specs/auth/spec.md` 内容为空，增量 ADDED 一条需求
- **THEN** 生成 `# auth` / `## Purpose` / `## Requirements` 头并追加该需求

#### Scenario: 主规格后面还有其他小节
- **WHEN** 主规格在 `## Requirements` 之后还有 `## 术语`
- **THEN** 新需求插在 `## 术语` 之前，不落进错误的小节

#### Scenario: 重复执行
- **WHEN** 对同一变更再次运行 `sync`
- **THEN** 该需求标记为 skip，主规格文本不变

#### Scenario: 同名不同内容
- **WHEN** ADDED 的需求与主规格已有同名需求内容不同
- **THEN** 报错"ADDED 但主规格中已存在且内容不同，应改为 MODIFIED"，不写任何文件

### Requirement: 合并 MODIFIED 需求
系统应用增量里的需求块整块替换主规格中的同名需求；主规格中不存在时报错；内容已一致则跳过。

#### Scenario: 整块替换
- **WHEN** MODIFIED 的需求正文与主规格不同
- **THEN** 主规格中该需求从 `### Requirement:` 到下一个 `###`/`##` 之前的内容被整块替换

#### Scenario: 目标不存在
- **WHEN** MODIFIED 的需求在主规格中不存在
- **THEN** 报错"MODIFIED 但主规格中不存在"，不写任何文件

### Requirement: 合并 REMOVED 需求
系统应从主规格中删除同名的整条需求块；主规格中已不存在时视为已删除，跳过。

#### Scenario: 删除已有需求
- **WHEN** REMOVED 的需求在主规格中存在
- **THEN** 该需求块（含场景）从主规格移除

#### Scenario: 已删除过
- **WHEN** REMOVED 的需求在主规格中已不存在
- **THEN** 不报错，标记为 skip

### Requirement: 原子写盘
系统应先把所有增量在内存中合并，任一需求合并失败时退出并声明"未写入任何文件"；全部成功后才逐个写入，且统一以 UTF-8 + LF 写入避免行尾污染 diff。

#### Scenario: 第二个 capability 失败
- **WHEN** 第一个 capability 的增量合并成功，第二个报错
- **THEN** 两个主规格文件都不被改写

#### Scenario: 全部成功
- **WHEN** 所有增量合并成功且有变化
- **THEN** 逐条打印 `[ok] <小节> <cap> / <需求名>`，最后输出"已同步到主规格"

#### Scenario: 没有增量
- **WHEN** 变更的 `specs/` 下没有增量文件
- **THEN** 输出"没有可合并的增量，主规格未改动"
