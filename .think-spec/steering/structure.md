# 结构约定

## 目录组织

```
d:\code\skill\
├── think-spec/                # 主 skill：总览 + 共享资源（其余 5 个都依赖它）
│   ├── SKILL.md               #   三系统分工、目录约定、命令表、硬性规则
│   ├── scripts/spec_cli.py    #   唯一的 CLI，12 个子命令
│   ├── assets/                #   模板：config.yaml、steering/*.md、change/*.md
│   ├── references/            #   spec-format / steering / brownfield / integrations
│   └── tests/test_cli.py      #   CLI 端到端回归（15 个用例），改动 spec_cli.py 后必跑
├── think-spec-init/           # 命令 skill，各只有一个 SKILL.md
├── think-spec-proposal/
├── think-spec-apply/
├── think-spec-archive/
├── think-spec-status/
├── dist/                      # 打包产物 <name>.zip（由 package_skill.py 生成）
└── .think-spec/               # 本仓库自己的规格目录（dogfooding）
```

- 运行时安装到 `~/.codebuddy/skills/`，6 个目录必须平级：命令 skill 通过 `../think-spec/` 引用共享资源。

## 新代码放哪里

- 新的 CLI 子命令：`think-spec/scripts/spec_cli.py`，写 `cmd_<name>` + `main()` 里 `add_parser`；同时更新主 `SKILL.md` 的命令列表。
- 新的流程 / 判断：写到对应命令 skill 的 `SKILL.md`；跨命令共用的规则写主 `SKILL.md` 的"硬性规则"。
- 新的外部系统对接规则：只写 `think-spec/references/integrations.md`。
- 新模板：`think-spec/assets/`，并在 `spec_cli.py` 的 `init` / `new` 里复制。
- 新参考资料：`think-spec/references/<主题>.md`，在主 `SKILL.md` 的"参考资料"登记。
- 源文件改动后要同步到 `~/.codebuddy/skills/` 并重新打包 `dist/`。
- 改了 `spec_cli.py` 的任何行为：先在 `think-spec/tests/test_cli.py` 加用例再改，跑 `python -X utf8 -B think-spec/tests/test_cli.py` 全绿后再同步。

## 命名规则

- skill 目录用 kebab-case，命令 skill 以 `think-spec-` 为前缀。
- 变更名用 kebab-case 动词短语，并以 `add-` / `change-` / `remove-` / `fix-` 开头。
- capability 名用 kebab-case 单个名词短语，与 `specs/` 目录名一致。
- 归档目录固定 `YYYY-MM-DD-<change>`，查找时必须整体精确匹配。
- Python 函数 / 变量 snake_case；需求名在 capability 内唯一，改名 = REMOVED + ADDED。

## 与 specs 的对应

| capability（规划） | 对应目录 |
|---|---|
| CLI（init / new / list / status / validate / sync / archive / check） | `think-spec/scripts/spec_cli.py` |
| 规格导出（export / export-spec） | `spec_cli.py` 的配置 / 导出段 |
| 外部集成（think-tpad 绑定与流转、doc-share 分类与推送） | `references/integrations.md` + 各命令 skill |
| 命令流程（init / proposal / apply / archive / status） | 各命令 skill 的 `SKILL.md` |
