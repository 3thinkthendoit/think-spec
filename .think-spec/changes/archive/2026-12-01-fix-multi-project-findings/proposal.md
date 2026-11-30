# fix-multi-project-findings

## 为什么
多项目端到端测试（绿地 / 存量 / 无外部绑定 / tpad 与 doc-share 全链路，共 28 条发现，见 `TEST-FINDINGS.md`）暴露出几类会静默丢数据或让流程走不通的问题：

- 并行变更同时 MODIFIED 同一条需求，后归档的静默覆盖先归档的，`validate` 与 `archive` 都不提示。
- MODIFIED 一条没写场景的需求，归档照常合并，原有场景被整块替换丢掉，之后 `check` 才红。
- 变更在 proposal 阶段已写入 `work_item`，归档后 `pending` 因"键已存在"不再列出，知识库里永远缺这篇记录。
- `config.yaml` 的空值被读成 `{}`，导致"知识库是否已绑定"误判。
- `link` 接受非法名称、悬空对象、负数 ID，并把 CRLF 配置整体改成 LF。
- `pending --json` 在没有待补推时输出中文句子，调用方 `JSON.parse` 直接抛错。

## 目标
- 归档不再产生无场景需求，并行变更的冲突在 `validate` 阶段就可见。
- `pending` / `status` 的"待补推"判定只看 `doc`，未绑定知识库时明确说明而不是刷噪音。
- `link` 校验输入、支持 `work_item`、保持文件原换行符与 BOM。
- 同名变更在 `new` 阶段就被拦住，而不是任务写完才在 `archive` 失败。

## 非目标
- 不做"变更创建时的基线哈希"式的严格冲突检测，只给警告。
- 不改 `check` 的判定规则，不改 tpad / doc-share 的后端。
- 不自动删除空的 capability，只提示。

## 验收标准
- [x] 并行变更触碰同一条需求时 `validate` 给出警告并点名对方变更
- [x] 合并结果含无场景需求时 `sync` / `archive` 拒绝，主规格与变更目录都不变；`--force` 可放行
- [x] 增量小节下没有需求块时 `validate` 报错
- [x] `pending` 对"只有 work_item、没有 doc"的已归档变更仍列为待补推
- [x] 未绑定知识库时 `pending` 说明未绑定、`pending --json` 输出 `[]`
- [x] `link` 拒绝非法名称、不存在的对象、非正整数 ID；支持 `--field work_item`；保持 CRLF 与 BOM
- [x] `new` 遇到已归档的同名变更时拒绝并给出改名建议
- [x] `config.yaml` 的空叶子键读成空字符串，分组键仍是 `{}`
- [x] skill 文档补齐 `verifierId` 前置、`descriptionFormat`、关键词回退表、`link --field`
