# 需求写法

## 1. EARS 句式（用于 proposal.md 的需求陈述）

```
当 <触发条件> 时，系统应 <行为>。
系统应 <始终成立的行为>。
在 <状态> 下，若 <条件>，系统应 <行为>。
```

要求：一条需求只说一件事；不出现实现细节（不说"用 Redis"）；可验证。

## 2. 场景（Scenario）—— 所有需求都必须有

```
#### Scenario: <一句话描述场景>
- **WHEN** 用户提交空表单
- **THEN** 保存按钮保持禁用，并提示"必填项不能为空"
```

覆盖至少一条正常路径；有分支的必须补异常路径。

## 3. 增量标记（changes/<name>/specs/<capability>/spec.md）

| 标记 | 何时用 | 校验规则 |
|---|---|---|
| `## ADDED Requirements` | 主规格里没有的新需求 | 名字不能和主规格重复 |
| `## MODIFIED Requirements` | 改动已有需求的行为 | **必须整段重写**，不是只写 diff；名字必须在主规格存在 |
| `## REMOVED Requirements` | 删除需求 | 名字必须在主规格存在，块内写 `**Reason**` 与 `**Migration**` |

需求名在整个 capability 内唯一，一旦确定不要改名（改名 = REMOVED + ADDED）。

## 4. 完整增量示例

```markdown
## ADDED Requirements

### Requirement: 邮箱登录
系统应支持用户以邮箱 + 密码登录。

#### Scenario: 正确凭据
- **WHEN** 用户输入已注册邮箱和正确密码并提交
- **THEN** 跳转到首页，会话有效期 7 天

#### Scenario: 密码错误
- **WHEN** 用户输入错误密码
- **THEN** 显示"邮箱或密码错误"，不透露是哪一项错误

## MODIFIED Requirements

### Requirement: 密码强度
密码长度至少 12 位，必须包含字母和数字。

#### Scenario: 弱密码
- **WHEN** 用户输入 "abcdefgh"
- **THEN** 注册被拒绝并提示强度不足

## REMOVED Requirements

### Requirement: 用户名登录
**Reason**: 产品改为仅邮箱登录。
**Migration**: 现有用户名自动映射到绑定邮箱。
```

## 5. 任务引用需求（tasks.md）

每个任务下方用 `- **Requirements**: 名1, 名2` 指向增量中的需求名；`validate` 会检查引用是否存在。
