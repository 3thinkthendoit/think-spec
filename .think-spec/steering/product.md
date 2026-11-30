# 产品约定

## 目标用户

- 在 CodeBuddy 里用 AI 写代码、但希望"先想清楚再动手"的开发者与团队。
- 典型场景：新功能开发、需求调整、功能下线、bug 修复——先出需求 / 设计 / 任务三阶段文档，经用户逐阶段确认后再写代码。

## 核心问题

- AI 直接写代码容易偏离意图、漏掉边界；think-spec 用**规格驱动**把意图固化为可校验的需求（EARS + 场景），代码只做规格的实现。
- 需求散落在对话里会丢；用"**主规格 + 变更增量 + 归档**"维护长期有效的系统真相。
- 规格与协作 / 沉淀脱节；通过 MCP 把需求镜像到 think-tpad（工作项与进度）、把归档沉淀到 doc-share（知识库）。

## 范围

- 做：`.think-spec/` 目录的初始化与全生命周期（新建变更 → 设计 → 任务 → 实现 → 合并 → 归档）；对外部系统的幂等绑定与同步；导出可推送的 Markdown。
- 不做：项目管理本身（交给 think-tpad）；知识库检索引擎本身（交给 doc-share）；需求确认前的任何实现代码。
- 无行为变化的改动（纯重构、格式化、typo）不走变更流程。

## 术语表

| 术语 | 含义 |
|---|---|
| capability | 系统的一个能力域，主规格与增量的目录单位（`specs/<capability>/`） |
| 主规格 | `specs/<capability>/spec.md`，描述系统"实际如此"的行为，只能通过 `sync` 更新 |
| 变更（change） | 一次有行为变化的改动，目录 `changes/<name>/`，含 proposal / design / tasks / 规格增量 |
| 规格增量 | 变更里的 `specs/<cap>/spec.md`，用 ADDED / MODIFIED / REMOVED 标记 |
| 需求（requirement） | `### Requirement:` 段，EARS 风格，下辖若干 `#### Scenario:` |
| 归档 | 变更完成后 sync 进主规格，目录移到 `changes/archive/YYYY-MM-DD-<name>/` |
| steering | `steering/*.md`，项目长期约定，每次生成都先读 |
| 镜像 | think-tpad 上 requirement / bug 的描述，由本地规格渲染，只读 |
| links | `config.yaml` 里变更 ↔ 工作项 ↔ 知识库文档的 ID 映射 |
| 变更名前缀 | `add-` 新功能、`change-` 调整、`remove-` 删除、`fix-` 修 bug；决定工作项类型与知识库分类 |
