---
name: think-spec-archive
description: 收尾某个变更：校验规格与任务引用、勾选验收标准、把增量合并进主规格、归档到 changes/archive/，然后把 think-tpad 工作项流转到完成，并把主规格与变更记录推送到 doc-share 知识库。当用户显式调用此命令，或说"收尾/完成/归档 某个变更"时使用。
---

# think-spec archive

参数：变更名。为空时运行 `list` 让用户选。

共享资源：`$TS` = 本 SKILL.md 所在目录的兄弟目录 `../think-spec/`
- CLI：`$TS/scripts/spec_cli.py`
- 参考：`$TS/references/integrations.md`（tpad 流转、doc-share 推送、links 幂等规则）

## 步骤

1. `python -X utf8 $TS/scripts/spec_cli.py status <change>`
   - 校验有错误 → 列给用户，修复规格/任务文件后再继续；不得用 `--force` 跳过。
   - 任务未完成 → 列出未完成项，询问用户是补做（转 `think-spec-apply`）还是带 `--force` 归档。
2. 对照 `proposal.md` 的验收标准逐条核对代码/测试是否满足，在 proposal 中勾选；无法确认的条目标注原因。
3. 展示本次将合并的内容（ADDED / MODIFIED / REMOVED 各哪些需求），**等用户确认**。
4. 运行 `python -X utf8 $TS/scripts/spec_cli.py archive <change>`（内部先 sync 再移入 `changes/archive/YYYY-MM-DD-<change>/`，可重复执行）。
5. 运行 `python -X utf8 $TS/scripts/spec_cli.py check` 确认主规格每条需求都有场景。
6. 实现过程中若产生了新的项目约定（目录、命名、技术选型），更新对应 `steering/*.md`。
7. **think-tpad 流转**（`links.changes.<change>.work_item` 存在时）：`tpad_get_work_item` 读 `transitions[]`，按变更前缀选目标：
   - `add-*` / `change-*` → `tpad_states.done`（没配置才按 已完成 / 完成 / 已交付 匹配；整条需求被 REMOVED 的 `change-*` → 已关闭）
   - `remove-*` → 已取消 / 已关闭
   - `fix-*` → 已解决（已验证 / 关闭留给人）
   目标不在 `allowed` 但沿着 `allowed` 能走到（如 `in_progress → ready_for_test → testing → done`）就逐步流转，每步重读 `transitions[]`，最多 3 步；报 `TRANSITION_ACTOR_MISMATCH` 先按 integrations 的操作者规则设负责人 / 验证人再重试。`requiresReason` 时 reason 写"<change> 已归档"。人工状态（挂起 / 取消 / 关闭）不覆盖，报告即可。
8. **推送 doc-share**（`project.docshare_project_id` 已绑定时）：先 `python -X utf8 $TS/scripts/spec_cli.py pending --json`，它已经按 `links` 算出该建 / 该刷新哪些文档（含 `title` / `category_id` / `content`）：`mode` 为 `create` 的逐项 `docshare_create_doc` 后 `python -X utf8 $TS/scripts/spec_cli.py link <links路径> <文档ID>` 写回（不手写链接行）；`mode` 为 `update` 的用 `docshare_update_doc`（`doc_id` 已给出），推送成功后同样执行 `python -X utf8 $TS/scripts/spec_cli.py link <links路径> <同一文档ID>` 刷新 `doc_hash`，否则会一直显示待刷新；本地改过但知识库没跟上的文档会出现在这里。steering 有改动时同步更新对应的「项目约定」文档。
   若 `status` 列出"未完成的外部操作"：说明上次 create 可能成功但没写回，先按它给的幂等键 / 查重词去远端查重，命中就 `link` 复用，确认没有才重建。
9. 归档时报「基线偏离」：本变更创建后同一条需求已被别的归档改过，直接合并会覆盖。把主规格最新内容与增量对比给用户，由用户决定改写增量还是确认 `--force` 覆盖。
10. 任一外部步骤失败：**不回滚本地归档**，也不在 proposal 里手工记录——缺 ID 的对象会自动出现在 `spec_cli.py status` / `pending` 的"待补推"里，下次用 `pending --json` 补推即可。
11. 汇报：合并了哪些需求、归档路径、主规格当前 capability 与需求数、工作项流转结果、知识库文档 ID、是否还有待补推 / 待刷新。

## 规则

- 不改实现代码；验收标准不满足时停止并报告，不归档。
- 不直接编辑 `specs/` 下的主规格，改动只能通过 `archive`/`sync`。
- 任何 create 之前先查 `links` 与 doc-share 现有文档，避免重复；写完立即把 ID 写回 `config.yaml`。
