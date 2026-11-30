# 任务

- [x] 1.1 `validate`：小节下无需求块报错；标题大小写、`*` 列表的报错文案；并行变更冲突警告
  - **Requirements**: 校验增量小节, 校验需求块
- [x] 1.2 `sync`：合并后无场景拒绝（`--force` 放行）；新 capability 的 Purpose 占位与需求清零提示
  - **Requirements**: 合并前校验
- [x] 1.3 `new` / `archive`：已有同名归档变更时拒绝并建议改名
  - **Requirements**: 归档目标先于合并检查
- [x] 1.4 `load_config`：空叶子键读成 `""`，分组键保持 `{}`
  - **Requirements**: 空值的读取
- [x] 1.5 `pending` / `status` / `link`：按 `doc` 判定、未绑定提示、`--json` 恒为合法 JSON、`link` 校验与 `--field work_item`、保持换行符与 BOM
  - **Requirements**: 待补推清单与链接写回
- [x] 2.1 回归脚本 11 组 34 项断言全部通过；真实仓库 `check` / `status` / `pending` 行为不变
  - **Requirements**: 合并前校验, 待补推清单与链接写回
- [x] 3.1 skill 文档：integrations / proposal / apply 补 `verifierId` 前置、`descriptionFormat`、关键词回退表、`link --field`
  - **Requirements**: 待补推清单与链接写回
- [x] 4.1 同步 6 个 skill 到安装目录并重新打包
  - **Requirements**: 待补推清单与链接写回
