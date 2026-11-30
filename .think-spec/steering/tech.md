# 技术约定

## 技术栈

- Skill 文档：Markdown，每个 skill 一个目录，入口 `SKILL.md` 带 YAML frontmatter（`name` / `description`）。
- CLI：Python 3，**仅标准库**（argparse / pathlib / re / shutil），单文件 `think-spec/scripts/spec_cli.py`。
- 外部集成：通过 MCP 调用 `tpad`（think-tpad）与 `docshare`（doc-share），不在 CLI 内实现任何 HTTP 客户端。
- 打包：CodeBuddy 自带的 `skill-creator/scripts/package_skill.py`，产物在 `dist/<name>.zip`。

## 编码约定

- CLI 统一以 `python -X utf8 spec_cli.py <cmd>` 调用，规避 Windows GBK 控制台输出问题。
- CLI 只做确定性的文件操作与校验，不调用 AI、不访问网络；需要判断的步骤写在 SKILL.md 里由 AI 执行。
- `config.yaml` 用自写的缩进解析器读取（不支持列表与多行字符串）；改模板时不要引入这两类语法。
- 错误直接 `sys.exit(信息)`，信息用中文、说清怎么修；退出码非零表示失败。
- 导出给知识库的内容必须去掉模板里的 HTML 注释与首个 H1，避免知识库里出现填写说明和重复标题。
- 命令 skill 只写流程与判断，工具契约、字段映射等**只写在** `references/integrations.md`，各 skill 引用不重复。
- SKILL.md 与 PowerShell 脚本保持 ASCII 或带 BOM，避免 PowerShell 5.1 按 GBK 读取出错。

## 测试策略

- 仓库没有持久化测试目录；改动 CLI 后用临时脚本做端到端验证（临时目录里 init → new → archive → export 全链路）。
- `tpad-mcp` 的纯函数（`resolveTransition` 等）有 `node --test` 单测，改完必须跑。
- doc-share / think-tpad 侧改动后至少 `go build ./...` + 相关包 `go test`。
- 发布前对全部 6 个 skill 跑一次 `package_skill.py`，frontmatter 缺失会直接失败。

## 禁止事项

- 不给 CLI 增加第三方依赖；不在 CLI 里写 MCP 调用。
- 不在主规格里直接写"应该如此"的内容；改动主规格只能通过 `sync`。
- 不跳过阶段确认，不在用户确认前写实现代码。
- 不凭记忆写 think-tpad 的状态流转目标，一切以 `tpad_get_work_item` 返回的 `transitions[]` 为准。
- 外部写操作前必须先查 `config.yaml` 的 `links`，禁止不查就 create（会重复创建）。
- 不把密钥写进任何会提交的文件；`.env` / `mcp.config.json` 只放在各自仓库的 `.gitignore` 覆盖位置。
