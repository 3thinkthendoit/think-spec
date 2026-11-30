# 任务: change-check-failure-style

## 1. 实现
- [x] 1.1 修改 `think-spec/scripts/spec_cli.py` 的 `cmd_check`：无场景需求的输出前缀 `!` → `  [x]`，其余逻辑不动
  - **Requirements**: 校验主规格格式

## 2. 验证
- [x] 2.1 端到端测试（临时脚本）：无场景需求 → `  [x] cap / 需求名: 没有场景`、退出 1、不含 `! cap /`
  - **Requirements**: 校验主规格格式
- [x] 2.2 端到端测试：多个失败项逐行 `[x]`；全部通过 → `cap: N 条需求`、退出 0；`check no-such-cap` → `  [x] ... 主规格文件不存在`
  - **Requirements**: 校验主规格格式

## 3. 收尾
- [x] 3.1 同步 `spec_cli.py` 到 `~/.codebuddy/skills/` 并重新打包 `dist/think-spec.zip`
  - **Requirements**: 校验主规格格式
