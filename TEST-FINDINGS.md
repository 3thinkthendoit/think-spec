# think-spec 多项目测试：问题与改进记录

每条：编号 / 严重度（高=流程走不通或静默丢数据，中=需绕行或误导，低=体验）/ 现象 / 根因 / 处置（待修 / 已修 / 不修+理由）。

## 测试环境约束
- tpad 无建项目、删工作项工具：测试只用 2 号「测试项目」，工作项标题前缀 `[e2e]`，测完流转到终态但无法删除。
- doc-share 每个测试项目建独立临时项目，测完删除（文档随项目回到未分组，需单独删）。
- 1、3 号 tpad 项目疑似真实项目，不碰。

## 覆盖进度
- [x] A 绿地：init / new 命名校验 / 模板原样校验 / ADDED 新 capability / 归档 / pending
- [x] B 存量：CRLF/BOM 主规格、change 跨 capability、remove、3 个并行变更、REMOVED 清空 capability
- [x] C 无外部绑定：fix 流程、config 解析、link 非法输入、格式异常 (tpad_states 回退仍待 E 验证)
- [x] D 边界：CRLF 配置、steering、800 条需求性能
- [x] E 外部系统全链路（tpad 2 号项目 + doc-share 临时项目 9）

## 问题清单

| # | 严重度 | 现象 | 根因 | 处置 |
|---|---|---|---|---|
| T-01 | 中 | `tpad_get_project` 单次返回约 15k token，init 只需要 `project` 与 `bindings[].states` | 响应带完整 `fieldTemplates` | 已修（integrations 补读取提示） |
| T-02 | 低 | 访问不存在的 tpad 项目 ID 返回 `404 (RESOURCE_NOT_FOUND): [object Object]` | 运行中的 MCP 还是旧版本（源码已修，需重启 MCP 才生效） | 已修已验证：think-tpad `e1b284b4`；用新代码起子进程复现同一请求返回 `{}`；IDE 里的 MCP 重启后生效 |
| T-03 | 中 | 同一天对同名变更第二次归档被拒：`归档目标已存在 ...\2026-12-01-add-login`，且此时变更目录已建、任务已写完，只能改名或次日再归档 | `archive` 目标目录名是 `日期-变更名`，没有序号；`new` 又允许在归档后重建同名变更 | 已修 |
| T-04 | 低 | `new -x` 这类以 `-` 开头的名字，argparse 报 usage（exit 2），不是友好的"变更名非法"提示 | 参数在进入 `cmd_new` 前就被 argparse 当成选项 | 不修：行为正确，仅文案不同 |
| T-05 | 中 | 归档生成的主规格 `## Purpose` 永远是 `(待补充)`，且之后没有任何环节提醒补。`pending --json` / 知识库推出去的就是这个占位符 | `merge_block` 新建主规格时写死占位；`brownfield.md` 只在存量 init 时要求写 Purpose，绿地项目的 add-* 归档没有对应步骤 | 已修（归档提示） |
| T-06 | 低 | 模板原样 `validate` 时 4 条"任务没有引用需求"警告 + 1 条错误，刷屏但信息量只有"缺增量" | 模板里的占位任务 `1.1` 等也被当成真任务 | 已修：`parse_tasks` 过滤只有编号的任务；变更 `fix-placeholder-tasks` |
| T-07 | 低 | `pending --json` 在没配置 docshare 项目时 `project_id`/`category_id` 为 null，没有任何提示 | `_int` 把缺失静默转 None | 已修 |
| T-08 | 低 | 绿地项目 `pending` 把"变更: add-login"和"规格: auth"列为待补推，但没绑定知识库时这是噪音 | `pending_docs` 不看 `docshare_project_id` 是否绑定 | 已修 |
| T-09 | 高 | 两个进行中的变更同时 MODIFIED 同一条需求（`下单`），`validate`/`status` 都 0 错 0 警；先后归档后，后归档的**静默覆盖**先归档的改动（主规格里 flow 加的"校验库存/库存不足"场景丢了），`archive` 还打印成功 | `validate` 只对比"变更 vs 主规格"，不看其他进行中的变更；MODIFIED 是整块替换，没有基线校验 | 已修（警告） |
| T-10 | 中 | REMOVED 掉一个 capability 的全部需求后，留下只有 `## Purpose` 的空壳 `specs/notify/spec.md`；`check`/`list` 显示 `notify: 0 条需求`，`pending` 还会把它当"待推规格" | `merge_block` 删除需求块后不会清理空 capability | 已修（提示） |
| T-11 | 低 | 并行变更 `status` 排序是按目录名字母序，看不出哪个先开始 | 没有创建时间/顺序记录 | 不修 |
| T-12 | 低 | `archive` 的同步输出把 flow 内的 `ADDED notify / 短信通知` 排在 `order` 前，按文件名字母序而非变更文档内的顺序 | `delta_files` 用 sorted glob | 不修 |
| T-13 | 高 | `fix-*` 里 MODIFIED 一条没写场景：`validate` 只警告，`archive` 照常合并——整块替换后主规格**丢掉了原有场景**，之后 `check` 才红 | MODIFIED 是整块替换；"没有场景"对 ADDED/MODIFIED 只记警告，归档不拦 | 已修 |
| T-14 | 中 | `link changes.x y`（名字含空格）和不存在的变更名都被接受并写进 config，产生非法/悬空的 key；`link specs.pay -5` 接受负数 ID | `set_link` 只校验 section 与"不含点"，不校验名称合法性、不校验对象存在、不校验 ID>0 | 已修 |
| T-15 | 中 | 增量文件只有 `## ADDED Requirements` 标题而没有任何需求，`validate` 报"校验通过"，归档后什么也没合并 | 只检查"有没有小节标题"，不检查小节下是否有需求块 | 已修 |
| T-16 | 低 | 小节标题写成小写 `## added requirements`、tasks 用 `* [x]` 星号列表，报错文案只说"没有 ## ADDED/... 小节""没有 - [ ] 1.1 形式的任务"，不提示大小写/只支持 `-` | 报错信息没说明格式敏感点 | 已修 |
| T-17 | 低 | tasks 的嵌套子任务（`  - [ ] 1.1.1`）不计入进度，且引用行挂到父任务上，进度 0/1 | `parse_tasks` 只认顶层 | 不修：约定任务扁平 |
| T-18 | 低 | config 里空值（`name:`）被解析成 `{}` 而不是空串/None，skill 或脚本读到的是 `{}` | 自写 YAML 子集解析器把"空值后面可能有子块"当成空映射 | 已修 |
| T-19 | 中 | 配置文件是 CRLF 时，`link` 写回后整个文件被改成 LF（36 行全变），在 Windows 上会让 git 出整文件 diff | `set_link` 用 `splitlines()` + `"\n".join` 重写，丢了原换行符 | 已修 |
| T-20 | 中 | `pending --json` 无待补推时输出中文句子"知识库已同步：…"而非 `[]`，调用方 `JSON.parse` 直接抛错 | `cmd_pending` 在判空时先 print 文案就 return，没看 `--json` | 已修 |
| T-21 | 低 | 新建变更 `status` 时 1 错误 + 4 警告里 4 条是模板占位任务"没有引用需求"，刷屏（同 T-06） | 同 T-06 | 已修（并入 T-06） |
| T-22 | 低 | 800 条需求 `check` 与 `archive` 均 0.11s | — | 无问题 |

| T-23 | 高 | 变更在 proposal 阶段已写入 `links.changes.<name>: {work_item: 6}`，归档后 `pending`/`status` **不会**把它列为待补推（只列了主规格）；知识库里永远缺这篇变更记录且无任何提示 | `pending_docs` 用 `name in links["changes"]` 判断，只看键是否存在，不看 `doc`；`specs`/`steering` 同理（只有 `link` 写入过的才有键，所以此前没暴露） | 已修 |
| T-24 | 中 | `link` 只能写 `doc`，工作项 ID（`work_item`）没有对应命令，proposal/skill 只能让 AI 手改 config.yaml 的行内映射，易写坏 | CLI 缺 `link --work-item` | 已修：`link <路径> <id> --field work_item` |
| T-25 | 中 | 对照组验证：没有负责人的需求 `ready → in_progress` 报 `TRANSITION_ACTOR_MISMATCH`；按 skill 写的 `{version, fields:{assigneeId}}` 修复后重试成功；`in_progress → ready_for_test` 缺验证人报 `REQUIRED_FIELD_MISSING`，补 `verifierId` 后可继续 | skill 文档的修复路径有效；但 apply 阶段只处理了 `assigneeId`，`verifierId` 要到 archive 的多步流转才暴露 | 已修（文档） |
| T-26 | 中 | 2 号项目的状态键与 4 号一致（`proposed/ready/in_progress/ready_for_test/testing/done`），但没配 `tpad_states` 时，proposal 阶段"按关键词 评审/确认/已计划"匹配会全部落空（状态标签是"待开发"） | 回退关键词里没有"待开发/待办" | 已修（文档） |
| T-27 | 低 | 创建工作项后 `data.descriptionFormat` 默认为 `text`，skill 里写的 markdown 描述（含代码块）会按纯文本展示 | `tpad_create_work_item` 未传 `descriptionFormat` | 已修（文档） |
| T-28 | 低 | doc-share 创建文档返回里 `creator_region: "Reserved"`，不影响使用 | 本机 IP | 无问题 |
| T-29 | 中 | 归档后 `pending` / `export` 的变更记录内嵌「合并后的主规格」全文；变更涉及多个 capability 时成倍膨胀（think-tpad `fix-workspace-watch-dedup` 两篇主规格约 690 行），且主规格文档后续更新后变更记录里的副本过期 | `render_change` 归档分支按 capability 追加主规格全文，而主规格本有独立文档（`export-spec`） | 已修：默认只在「涉及的主规格」下列 capability 与文档 ID；`export --with-specs` 保留内嵌全文 |

## 处置汇总（共 29 条）

| 状态 | 条目 |
|---|---|
| 已修 | T-03 T-05 T-06 T-07 T-08 T-09 T-10 T-13 T-14 T-15 T-16 T-18 T-19 T-20 T-21 T-23 T-24 T-29 |
| 已修（仅文档） | T-01 T-25 T-26 T-27 |
| 不修（有理由） | T-04 T-11 T-12 T-17 |
| 无问题 | T-22 T-28 |
| 待用户操作 | T-02（源码已修、已单测、已用新代码复现验证；IDE 里的 MCP 进程重启后生效） |

T-05、T-10 只做提示不做拦截；T-09 只做警告不做阻断（取舍见变更 `fix-multi-project-findings` 的设计文档）。

回归用例已纳入仓库：`think-spec/tests/test_cli.py`，17 个用例（多项目测试的 34 项断言整理为 unittest），`python -X utf8 -B think-spec/tests/test_cli.py` 运行，改动 `spec_cli.py` 后必跑。

修复本身走了变更流程并归档：`fix-multi-project-findings`（知识库文档 96，tpad 工作项 8）、`fix-placeholder-tasks`（知识库文档 97，tpad 工作项 9），受影响的主规格文档 87/90/91/92/94 已刷新。

## 遗留 / 建议
- T-09 的真正并发保护需要创建变更时记基线哈希，成本较高，暂未做。
- `pending` 只看 `links` 里有没有 `doc`，不比较内容：主规格被后续变更改了但已有文档 ID 时不会列为待补推，需要手动 `export-spec` + `docshare_update_doc` 刷新（本轮 87 就是这么刷的）。建议后续在 `links` 里记内容哈希。
- tpad 工作项 6、7（项目 2，`[e2e]` 前缀）无删除工具，需在页面上手工清理。
- tpad 工作项 8、9（项目 4）停在 `verifying`：`verifying → closed` 要求操作者是验证人且不是修复人，密钥用户自己修自己验的 bug 无法关闭，需换验证人或由用户明确同意 `overrideActor`。
- bug 的流转（`new → confirmed → fixing → verifying → closed`）与需求不同，`tpad_states` 只映射需求；已写进 `integrations.md`。
- doc-share "非法入参返回 500"：本轮用不存在的项目 / 分类 / 文档 ID 实测 create 与 update，均返回 400 / 404，无法复现，未改代码。
- doc-share 启动方式：README 就是前台运行 `doc-share -config config.yaml`，机器上没有服务 / 计划任务 / 启动脚本，所以没有可"接回"的机制。当前运行的进程就是带 `pgfts.go` 修复的构建（`doc-share` 仓库已提交）。要开机自启需要另注册计划任务或服务。
- 提交记录：`think-spec` 已推到 GitHub `3thinkthendoit/think-spec`（main）；`think-tpad` `e1b284b4` 只含 `client.js` / `index.js` 中我的 hunk 与新增单测，`resolveTransition` 等你的改动仍留在工作区；`doc-share` 只提交了 `pgfts.go`。两个 Go 仓库都只 commit、未 push。

## 双轮代码审查（2026-12-01，基于 `4648c7d`）
范围：`spec_cli.py` 全量、`tests/test_cli.py`、`doc-share/internal/search/pgfts.go`。已修（均补了回归用例，未提交）：
- **P1** `archive` 不校验变更名：`archive ../outside` 会把 `changes/` 之外的目录 move 进归档。修法：与 `new` 共用 `check_change_name`。
- **P2** `sync` 日志：`ok/skip` 与整个能力的起点比较，前一块真的改了之后，已合并过的块也显示 `ok`。修法：逐块比较。
- **P2** `pgfts.go` 按 `cfgname` 查 `pg_ts_config` 取首行，多 schema 同名时可能拿错；改为 `?::regconfig::text`，与非限定名引用同一套 search_path 规则。

未修（P3，记录）：`validate` 对每个进行中变更各解析一遍其他变更（O(n²)）；`find_blocks` 对主规格重名需求静默覆盖、`check` 不报重名；任务引用只按需求名匹配、不含 capability；`load_config` 混用 Tab 缩进会错位、`set_link` 的 `splitlines()` 会规范化罕见的 Unicode 行分隔符；`client.js` 在 detail 为 `undefined` 时文案为 "undefined"（既有行为，非回归）。

