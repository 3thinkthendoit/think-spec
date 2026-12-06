---
name: think-spec-status
description: 只读查看 think-spec 状态：主规格有哪些 capability 与需求、进行中的变更及任务进度、校验错误、外部绑定是否完整（think-tpad 工作项 / doc-share 文档）以及待补推的文档；也可检索 doc-share 知识库回答"知识库里怎么规定的"。当用户显式调用此命令，或说"规格状态/有哪些变更/进度如何/知识库里怎么规定"时使用。
---

# think-spec status

参数（可选）：变更名或 capability 名；为空时显示全部。

共享资源：`$TS` = 本 SKILL.md 所在目录的兄弟目录 `../think-spec/`
- CLI：`$TS/scripts/spec_cli.py`
- 参考：`$TS/references/integrations.md`

## 步骤

1. 没有 `.think-spec/` → 报告未初始化，建议用 `think-spec-init`，停止。
2. 运行 `python -X utf8 $TS/scripts/spec_cli.py list` 与 `python -X utf8 $TS/scripts/spec_cli.py status`。
3. 读 `config.yaml`，检查绑定完整性并列出缺失项及补法：
   - `project.tpad_project_id` 缺 → 提示绑定项目
   - `project.docshare_project_id` / `docshare_categories` 缺 → 提示创建知识库（`think-spec-init` 第 4 步）
4. 对每个变更，从 `links.changes.<change>` 读工作项 ID / 文档 ID；有工作项 ID 时 `tpad_get_work_item` 显示 think-tpad 当前状态（只读）。本地任务已完成但工作项仍是"开发中"、或已归档但缺 `doc` 的，列为待处理。
5. 用户问"知识库里怎么规定 / 有没有相关文档"时：`docshare_search_docs`（传 `project_id`）→ 对最相关的 1–3 条 `docshare_get_doc` 读全文后回答，并注明来源文档标题。
6. 按下面格式汇报，只读不改任何文件：

```
绑定
  think-tpad 项目 <id 或 未绑定>   doc-share 知识库 <id 或 未绑定>
主规格
  - <capability>  <n> 条需求  [doc <id>]
进行中的变更
  - <change>  任务 <done>/<total>  校验 <e> 错误 <w> 警告  [工作项 <id>: <状态>]
    [x] <错误>
    ! <警告>
待处理
  - <外部同步缺失项 / 待刷新文档 / 未完成的外部操作>
```

7. 给出下一步建议：有错误 → 修规格再继续（「基线偏离」表示主规格已被别的归档改过，先对照更新增量）；任务未完成 → `think-spec-apply`；全部完成且校验通过 → `think-spec-archive`；无变更 → `think-spec-proposal`；有待补推 → `spec_cli.py pending --json` 按 `mode` 逐项 create / update，create 的用 `spec_cli.py link <links路径> <文档ID>` 写回，update 的推送后用同一 ID 再 `link` 一次刷新 `doc_hash`；有"未完成的外部操作" → 先按它给的幂等键 / 查重词去远端查重，命中就 `link` 复用。
8. 用户指定了 capability 名时，额外读 `specs/<capability>/spec.md` 并列出每条需求的名称与场景数。
