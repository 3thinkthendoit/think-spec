---
name: think-spec-init
description: 初始化规格驱动开发环境并绑定外部系统。在项目根目录创建 .think-spec/，绑定 think-tpad 项目与 doc-share 知识库（没有则自动创建），提炼 steering，存量项目还会扫描代码反推主规格。当用户显式调用此命令，或说"初始化 think-spec / 初始化规格 / 绑定项目 / init spec"时使用。
---

# think-spec init

目标：让项目具备 `.think-spec/` 目录、完成两个外部系统的绑定，并尽可能填满初始内容，而不是留空模板。

共享资源位于本 SKILL.md 所在目录的兄弟目录 `../think-spec/`（下文记为 `$TS`）：
- CLI：`$TS/scripts/spec_cli.py`
- 模板：`$TS/assets/`
- 参考：`$TS/references/steering.md`、`$TS/references/brownfield.md`、`$TS/references/integrations.md`

## 步骤

1. 确认当前目录是项目根（含 `package.json` / `go.mod` / `.git` / `README` 之一）；不是则询问用户项目根在哪，并在该目录执行后续命令。
2. 运行 `python -X utf8 $TS/scripts/spec_cli.py init`。
3. **绑定 think-tpad 项目**：开放 API 密钥只能访问带项目 ID 的接口，**列不出项目**，所以项目 ID 由用户提供——请用户在 Think-TPAD 打开该项目，从页面地址 `/tpad/projects/<id>` 取 `<id>`。拿到后调用 `tpad_get_project` 核对：名称与 `config.yaml` 的 `project.name` 不一致 → 把实际名称给用户确认后再用；返回 `TOKEN_SCOPE`（密钥无权访问该项目）→ 提示用户换一把该项目的密钥或用户级密钥。核对通过后写入 `project.tpad_project_id`。再把返回的 `bindings[]` 里 `requirement` 与 `bug` 的 `states[]` 列给用户，确认三个语义键各对应哪个状态：`confirmed`（需求确认后）、`in_progress`（开始实现）、`done`（归档后），写入 `project.tpad_states`（如 `{confirmed: ready, in_progress: in_progress, done: done}`）；用户不确认就留空，命令 skill 会退回关键词匹配。最后问用户在 Think-TPAD 的用户 ID（个人中心可查，可跳过），写入 `project.tpad_user_id`——有了它建工作项时能直接设负责人 / 验证人，流转不会卡在 `TRANSITION_ACTOR_MISMATCH`。没有 `tpad` MCP 可用时，提示用户注册后继续，`tpad_project_id` 留空。
4. **绑定 doc-share 知识库**：调用 `docshare_list_projects` 按名字找；没有 → 直接 `docshare_create_project` 创建（名称 = `project.name`，描述写仓库路径），不用询问；创建失败才把 `docshare_project_id` 留空并说明原因。绑定成功后用 `docshare_list_categories` 核对 4 个分类（主规格 / 变更记录 / Bug 修复 / 项目约定）。**分类是用户级、跨项目共享的，不属于某个项目**：同名已存在就复用，只创建缺失的；把 4 个 ID 写入 `project.docshare_categories`。
5. 填 `steering/*.md`：读项目里的 `README`、`AGENTS.md`、`CLAUDE.md`、`.cursorrules`、构建配置、依赖清单，把内容提炼进 `product.md` / `tech.md` / `structure.md`。模板里的注释要删掉，不留空章节；确实无信息的小节写"暂无"。
6. 判断是否存量项目（已存在业务代码而不只是脚手架）：
   - 是 → 读 `$TS/references/brownfield.md`，按 capability 扫描代码，生成 `specs/<capability>/spec.md`。capability 数量控制在 5–15 个；先列清单给用户确认再逐个写。
   - 否 → 跳过，主规格随第一个变更归档产生。
7. 每写完一个 capability 运行 `python -X utf8 $TS/scripts/spec_cli.py check <capability>`。
8. **发布 steering 到知识库**（`docshare_project_id` 已绑定时）：三份 steering 各建一篇文档，标题 `约定: 产品` / `约定: 技术` / `约定: 结构`，分类「项目约定」，内容为原文；文档 ID 写入 `links.specs` 同级的新键 `links.steering`（`product` / `tech` / `structure`）。推送失败不阻塞，记录到 `steering/` 目录下的说明并在摘要中提示。
9. 输出摘要：绑定结果（两个 ID、缺失项及原因）、steering 三份文件各写了什么、生成了哪些 capability 及需求数、知识库发布了什么，并提示下一步用 `think-spec-proposal` 新建变更。

## 规则

- 已存在 `.think-spec/` 时不要重复初始化，改为检查绑定是否完整、steering 是否需要补充，并报告 `status`。
- 只记录代码"实际如此"的行为；发现的 bug 作为后续变更处理，不写进主规格。
- 不要在此阶段写任何变更目录下的文件。
- 任何 ID 写入 `config.yaml` 后再进入下一步，避免中途失败丢失绑定。
