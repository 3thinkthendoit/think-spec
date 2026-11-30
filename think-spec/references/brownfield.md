# 存量项目生成主规格（brownfield）

当项目已有代码但 `specs/` 为空时，按下面步骤从代码反推主规格，不要凭空想象。

1. **划分 capability**：按用户可见的能力而非目录划分（如"用户认证""订单结算"），一个 capability 通常对应一个模块/路由组/服务。控制在 5–15 个。
2. **每个 capability 扫描**：入口（路由/命令/UI 事件）→ 核心逻辑 → 数据模型 → 测试。优先读测试文件，它们是最接近"场景"的东西。
3. **写 `specs/<capability>/spec.md`**：

```markdown
# <capability>

## Purpose
一两句说明这个能力解决什么问题。

## Requirements

### Requirement: <名字>
<现在系统实际的行为，用"系统应…"陈述>

#### Scenario: <从测试或代码路径提炼>
- **WHEN** ...
- **THEN** ...
```

4. **只记录"实际如此"，不记录"应该如此"**。发现的 bug 或不一致写进 `changes/` 作为新变更，不要在主规格里偷偷修正。
5. 每写完一个 capability 运行 `python scripts/spec_cli.py check <capability>`。
6. 全部完成后让用户审阅 Purpose 和 Requirement 名字，确认划分是否合理。
