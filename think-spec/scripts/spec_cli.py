#!/usr/bin/env python3
"""think-spec 命令行工具：管理 .think-spec 目录（主规格 / 变更增量 / 归档）。

用法:
  python spec_cli.py init                  在当前项目初始化 .think-spec
  python spec_cli.py new <change>          为变更创建 proposal/design/tasks 骨架
  python spec_cli.py list                  列出主规格与进行中的变更
  python spec_cli.py status [change]       查看任务进度与校验结果
  python spec_cli.py validate <change>     校验变更的增量规格与任务引用
  python spec_cli.py sync <change>         把增量合并进主规格
  python spec_cli.py archive <change>      sync 后把变更移入 archive
  python spec_cli.py check <capability>    检查主规格格式（场景完整性等）
  python spec_cli.py export <change>       导出变更为一篇 Markdown（进行中或已归档），用于推送知识库
  python spec_cli.py export-spec <cap>     导出主规格为一篇 Markdown，用于推送知识库
  python spec_cli.py pending [--json]       列出待补推/待刷新的知识库文档
  python spec_cli.py link <path> <id>       写回外部对象 ID（--field doc|work_item|version）
  python spec_cli.py plan <change>          生成外部操作参数（幂等键/查重词/镜像描述骨架）；--mark 登记未完成标记（仅发起 create 前）
"""
import argparse
import datetime
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT_NAME = ".think-spec"
SECTIONS = ("ADDED", "MODIFIED", "REMOVED")
REQ_RE = re.compile(r"^### Requirement:\s*(.+?)\s*$", re.M)
SEC_RE = re.compile(r"^## (ADDED|MODIFIED|REMOVED)\s+Requirements\s*$", re.M)
SCEN_RE = re.compile(r"^#### Scenario:", re.M)
TASK_RE = re.compile(r"^-\s+\[( |x|X)\]\s+(.+?)\s*$")
TASK_REF_RE = re.compile(r"^\s+-\s+\*\*Requirements?\*\*:\s*(.+?)\s*$")
TASK_NUM_RE = re.compile(r"^\d+(?:\.\d+)*\s*")


# ---------------------------------------------------------------- 通用
def find_root(start=None):
    p = Path(start or Path.cwd()).resolve()
    for d in [p, *p.parents]:
        if (d / ROOT_NAME).is_dir():
            return d / ROOT_NAME
    return None


def require_root():
    root = find_root()
    if not root:
        sys.exit("未找到 .think-spec 目录，请先运行: python spec_cli.py init")
    return root


def change_dir(root, name):
    d = root / "changes" / name
    if not d.is_dir():
        sys.exit(f"变更不存在: {d}")
    return d


def read(p):
    # utf-8-sig：自动去掉文件头 BOM，否则首行标题会带 \ufeff
    return p.read_text(encoding="utf-8-sig") if p.exists() else ""


def write(p, text):
    p.parent.mkdir(parents=True, exist_ok=True)
    # 固定 LF：否则 Windows 会把整个文件重写成 CRLF，sync 一次就污染全部 diff
    p.write_text(text, encoding="utf-8", newline="\n")


def split_refs(s):
    return [r.strip() for r in re.split(r"[,，]", s) if r.strip()]


# ---------------------------------------------------------------- 解析
def parse_delta(text):
    """返回 {section: [(req_name, block_text)]}。block 从 '### Requirement:' 到下一个 ### 或 ## 之前。"""
    out = {s: [] for s in SECTIONS}
    section, cur_name, buf = None, None, []

    def flush():
        if section and cur_name:
            out[section].append((cur_name, "\n".join(buf).rstrip() + "\n"))

    for line in text.splitlines():
        m = REQ_RE.match(line)
        if m:
            flush()
            cur_name, buf = m.group(1), [line]
            continue
        if line.startswith("### ") or line.startswith("## "):
            flush()
            cur_name, buf = None, []
            sec = SEC_RE.match(line)
            # 非增量小节的标题会把 section 置空，其后的需求成为"孤立需求"由 validate 报错
            section = sec.group(1) if sec else None
            continue
        if cur_name:
            buf.append(line)
    flush()
    return out


def find_blocks(text):
    """主规格: 返回 {req_name: (start, end)} 行号区间 [start, end)。"""
    lines = text.splitlines(keepends=True)
    starts = [i for i, l in enumerate(lines) if REQ_RE.match(l)]
    out = {}
    for s in starts:
        e = len(lines)
        for j in range(s + 1, len(lines)):
            if lines[j].startswith("### ") or lines[j].startswith("## "):
                e = j
                break
        name = REQ_RE.match(lines[s]).group(1)
        out[name] = (s, e)
    return out


def parse_tasks(text):
    """返回 [(done, title, [reqs])]。模板里只有编号、标题与引用都空的任务是占位，
    不计入（否则 status 一上来就是 4 条"没有引用需求"的警告）。"""
    tasks, cur = [], None
    for line in text.splitlines():
        m = TASK_RE.match(line)
        if m:
            cur = (m.group(1).lower() == "x", m.group(2), [])
            tasks.append(cur)
            continue
        r = TASK_REF_RE.match(line)
        if r and cur:
            cur[2].extend(split_refs(r.group(1)))
    return [t for t in tasks if TASK_NUM_RE.sub("", t[1]).strip() or t[2]]


def delta_files(cdir):
    return sorted((cdir / "specs").glob("*/spec.md"))


# ---------------------------------------------------------------- 基线（并发覆盖保护）
BASIS_NAME = ".basis.json"


def block_hash(text):
    """需求块内容哈希（短截断即可，只做本地比对）。"""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _spec_hashes(text):
    return {n: block_hash(b) for n, b in
            ((n, existing_block(text, n)) for n in find_blocks(text)) if b is not None}


def read_basis(cdir):
    """变更创建时主规格各需求块的哈希基线；没有返回 None（老变更）。"""
    p = cdir / BASIS_NAME
    if not p.exists():
        return None
    try:
        data = json.loads(read(p) or "{}")
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def write_basis(cdir, root):
    """把当前主规格全部需求块的哈希记为该变更的基线。"""
    data = {}
    specs = root / "specs"
    for d in sorted(specs.iterdir()) if specs.exists() else []:
        if d.is_dir():
            hs = _spec_hashes(read(d / "spec.md"))
            if hs:
                data[d.name] = hs
    write(cdir / BASIS_NAME, json.dumps(data, ensure_ascii=False, indent=1) + "\n")


def update_basis(cdir, caps_texts):
    """sync 成功后把已合并 capability 的基线刷新为合并后的内容，重复 sync 不误报基线偏离。"""
    basis = read_basis(cdir)
    if basis is None:
        return
    basis.update(caps_texts)
    write(cdir / BASIS_NAME, json.dumps(basis, ensure_ascii=False, indent=1) + "\n")


# ---------------------------------------------------------------- 校验
def validate(cdir, root):
    errors, warns = [], []
    for f in ("proposal.md", "tasks.md"):
        if not (cdir / f).exists():
            errors.append(f"缺少 {f}")
    if not (cdir / "design.md").exists():
        warns.append("缺少 design.md（小变更可忽略）")

    deltas = delta_files(cdir)
    if not deltas:
        errors.append("缺少 specs/<capability>/spec.md 增量文件")
    all_delta_reqs = {}
    basis = read_basis(cdir)
    others = {}  # 其他进行中的变更 → 它们触碰的 (capability, 需求名)
    changes_dir = root / "changes"
    for od in sorted(changes_dir.iterdir()) if changes_dir.exists() else []:
        if od.is_dir() and od.name not in ("archive", cdir.name):
            keys = {(f.parent.name, n) for f in delta_files(od)
                    for items in parse_delta(read(f)).values() for n, _ in items}
            if keys:
                others[od.name] = keys
    for df in deltas:
        cap = df.parent.name
        text = read(df)
        if not SEC_RE.search(text):
            errors.append(f"{df.relative_to(cdir)}: 没有 '## ADDED/MODIFIED/REMOVED Requirements' 小节"
                          "（标题区分大小写，如 '## ADDED Requirements'）")
            continue
        parsed = parse_delta(text)
        total = sum(len(v) for v in parsed.values())
        if total != len(REQ_RE.findall(text)):
            errors.append(f"{df.relative_to(cdir)}: 有 {len(REQ_RE.findall(text)) - total} 条需求位于 "
                          "ADDED/MODIFIED/REMOVED 小节之外，会被忽略")
        elif total == 0:
            errors.append(f"{df.relative_to(cdir)}: 增量小节下没有任何 '### Requirement:'，归档时什么都不会合并")
        main_text = read(root / "specs" / cap / "spec.md")
        main_blocks = find_blocks(main_text)
        for sec, items in parsed.items():
            for name, block in items:
                key = (cap, name)
                if key in all_delta_reqs:
                    errors.append(f"{cap}/{name}: 在增量中重复出现")
                all_delta_reqs[key] = sec
                if sec != "REMOVED" and not SCEN_RE.search(block):
                    warns.append(f"{cap}/{name}: 没有任何 '#### Scenario:'（sync / archive 会拒绝合并）")
                for other, other_keys in others.items():
                    if key in other_keys:
                        warns.append(f"{cap}/{name}: 进行中的变更 '{other}' 也在修改它，"
                                     "后归档的会整块覆盖先归档的，请先协调或串行归档")
                # 基线偏离（T-09 真正的并发保护）：创建变更后主规格里这条需求被改过
                # （通常是别的变更已归档），再合并会静默覆盖那些改动。
                # 没有基线文件（老变更）或基线为空 / 缺这条（创建时项目还没有这条需求）都不保护，
                # 保护从第一次 sync（它会补写基线）开始
                base = (basis or {}).get(cap, {}).get(name) if basis else None
                cur = existing_block(main_text, name)
                if base and cur is not None and block_hash(cur) != base:
                    if sec == "REMOVED":
                        errors.append(f"{cap}/{name}: 创建变更后主规格内容已变化（基线偏离），"
                                       "REMOVED 会连带丢掉这些改动；请对照最新主规格确认，或加 --force")
                    elif cur.rstrip() != block.rstrip():
                        errors.append(f"{cap}/{name}: 创建变更后主规格内容已变化（基线偏离），"
                                     "直接合并会覆盖这些改动；请对照最新主规格更新增量，或确认后加 --force")
                if sec == "REMOVED":
                    for field in ("Reason", "Migration"):
                        if f"**{field}**" not in block:
                            errors.append(f"{cap}/{name}: REMOVED 缺少 '**{field}**'（删除需求必须写明原因与迁移方式）")
                if sec == "ADDED" and name in main_blocks:
                    if existing_block(main_text, name) != block.rstrip():
                        errors.append(f"{cap}/{name}: ADDED 但主规格中已存在且内容不同，应改为 MODIFIED")
                if sec == "MODIFIED" and name not in main_blocks:
                    errors.append(f"{cap}/{name}: MODIFIED 但主规格中不存在，请检查需求名拼写")
                if sec == "REMOVED" and name not in main_blocks:
                    # 不存在时不算错误：可能是已 sync 过（archive 会再次 sync）
                    warns.append(f"{cap}/{name}: REMOVED 但主规格中不存在（若尚未 sync 过，请检查需求名拼写）")

    tasks = parse_tasks(read(cdir / "tasks.md"))
    if (cdir / "tasks.md").exists() and not tasks:
        errors.append("tasks.md 中没有任何已填写的任务：请把模板占位的 '- [ ] 1.1' 补上标题，"
                      "并在下方用 '- **Requirements**: ...' 引用增量中的需求（只识别以 '-' 开头的列表，不支持 '*'）")
    for done, title, reqs in tasks:
        if not reqs:
            warns.append(f"任务 '{title}' 没有引用任何需求（应写 '- **Requirements**: ...'）")
        for r in reqs:
            if not any(k[1] == r for k in all_delta_reqs):
                errors.append(f"任务 '{title}' 引用的需求 '{r}' 不在任何增量中")
    return errors, warns, tasks


# ---------------------------------------------------------------- 合并
def existing_block(main_text, name):
    """主规格中已有的同名需求块（去掉尾部空白），不存在返回 None。"""
    pos = find_blocks(main_text).get(name)
    if not pos:
        return None
    lines = main_text.splitlines(keepends=True)
    return "".join(lines[pos[0]:pos[1]]).rstrip()


def merge_block(main_text, cap, sec, name, block):
    """把一条增量需求合并进主规格文本并返回新文本；已合并且内容一致时原样返回（幂等）。"""
    lines = main_text.splitlines(keepends=True)
    blocks = find_blocks(main_text)
    pos = blocks.get(name)
    if sec == "REMOVED":
        if not pos:
            return main_text  # 已删除过
        del lines[pos[0]:pos[1]]
        return "".join(lines)
    if sec == "MODIFIED":
        if not pos:
            raise ValueError(f"{cap}/{name}: MODIFIED 但主规格中不存在")
        if existing_block(main_text, name) == block.rstrip():
            return main_text  # 已合并过
        return "".join(lines[:pos[0]]) + block + "\n" + "".join(lines[pos[1]:])
    # ADDED
    if pos:
        if existing_block(main_text, name) == block.rstrip():
            return main_text  # 已合并过
        raise ValueError(f"{cap}/{name}: ADDED 但主规格中已存在且内容不同，应改为 MODIFIED")
    # 插到 '## Requirements' 小节末尾（下一个 ## 标题之前），而不是文件末尾，
    # 否则主规格后面若还有别的 ## 小节，新需求会落进错误的小节
    header = f"# {cap}\n\n## Purpose\n\n(待补充)\n\n## Requirements\n\n"
    text = main_text if main_text.strip() else header
    if "## Requirements" not in text:
        return text.rstrip() + "\n\n## Requirements\n\n" + block
    lines = text.splitlines(keepends=True)
    start = next(i for i, l in enumerate(lines) if l.startswith("## Requirements"))
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if lines[j].startswith("## "):
            end = j
            break
    head = "".join(lines[:end])
    tail = "".join(lines[end:])
    if not head.rstrip("\n").endswith("## Requirements"):
        head = head.rstrip("\n") + "\n\n"
    return head + block + "\n" + tail


def sync(cdir, root, force=False):
    errors, _, _ = validate(cdir, root)
    if errors and not force:
        for e in errors:
            print(f"  [x] {e}")
        sys.exit("校验失败，未合并。修复后重试或加 --force。")
    # 老变更没有基线文件：以当前主规格为基线（保护从此刻开始），合并后再刷新
    if read_basis(cdir) is None:
        write_basis(cdir, root)
    # 先全部在内存中合并，任何一处失败都不写盘，避免部分合并
    pending, log, noscen, notes, basis_upd = [], [], [], [], {}
    for df in delta_files(cdir):
        cap = df.parent.name
        main = root / "specs" / cap / "spec.md"
        text = before = read(main)
        for sec, items in parse_delta(read(df)).items():
            for name, block in items:
                try:
                    merged = merge_block(text, cap, sec, name, block)
                except ValueError as e:
                    sys.exit(f"  [x] {e}（未写入任何文件）")
                # 和本块合并前的文本比：和 before 比的话，前面有一块真的改了，后面已合并过的也会显示 ok
                log.append(f"  [{'ok' if merged != text else 'skip'}] {sec:<8} {cap} / {name}")
                text = merged
                if sec != "REMOVED" and not SCEN_RE.search(existing_block(text, name) or ""):
                    noscen.append(f"{cap}/{name}")
        if text != before:
            pending.append((main, text))
            basis_upd[cap] = _spec_hashes(text)
            if not find_blocks(text):
                notes.append(f"{cap} 已没有任何需求；若整个能力已下线，请删除 specs/{cap}/")
            m = re.search(r"^## Purpose[ \t]*\r?\n(.*?)(?=^## |\Z)", text, re.M | re.S)
            if m and m.group(1).strip() == "(待补充)":
                notes.append(f"{cap} 的 Purpose 仍是占位符 '(待补充)'，请补一句话说明这个能力是做什么的")
    # 整块替换会丢掉原有场景：合并结果里出现无场景需求就拒绝，而不是等 check 事后报红
    if noscen and not force:
        for n in noscen:
            print(f"  [x] {n}: 合并后没有任何 '#### Scenario:'")
        sys.exit("拒绝合并：需求必须至少有一个场景（补上场景，或加 --force）。未写入任何文件。")
    if not log:
        print("没有可合并的增量，主规格未改动。")
        return
    for line in log:
        print(line)
    if not pending:
        print("主规格已是最新，未改动。")
        return
    for main, text in pending:
        write(main, text)
    update_basis(cdir, basis_upd)
    print("已同步到主规格。")
    for n in notes:
        print(f"  ! {n}")


# ---------------------------------------------------------------- 命令
def cmd_init(args):
    root = Path.cwd() / ROOT_NAME
    if root.exists():
        sys.exit(f"{root} 已存在")
    outer = find_root()
    if outer:
        sys.exit(f"上级目录已有 {outer}，不再嵌套创建；如确需新建请在其他目录运行 init")
    for sub in ("steering", "specs", "changes/archive"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    tpl = Path(__file__).resolve().parent.parent / "assets"
    for f in (tpl / "steering").glob("*.md"):
        shutil.copy(f, root / "steering" / f.name)
    shutil.copy(tpl / "config.yaml", root / "config.yaml")
    print(f"已初始化 {root}")
    print("下一步: 填写 steering/*.md；存量项目可让 AI 扫描代码后生成 specs/<capability>/spec.md。")


CHANGE_NAME_RE = re.compile(r"[a-z0-9][a-z0-9_-]*")


def check_change_name(name):
    """只允许 kebab-case：含分隔符或 '..' 的名字会把文件写到 changes/ 之外（new 创建、archive 移动）。"""
    if not CHANGE_NAME_RE.fullmatch(name):
        sys.exit(f"变更名非法: '{name}'。只能使用小写字母、数字、'-'、'_'，且以字母或数字开头")


def cmd_new(args):
    root = require_root()
    check_change_name(args.change)
    cdir = root / "changes" / args.change
    if cdir.exists():
        sys.exit(f"变更已存在: {cdir}")
    # 归档目录按 日期-变更名 命名、links 也按变更名为键：同名会在归档时冲突、在 links 里串号，
    # 所以在这里就拦住，而不是等任务写完才在 archive 阶段失败
    if archived_change_exists(root, args.change):
        sys.exit(f"已有同名的归档变更 '{args.change}'。请换个名字（例如 {args.change}-2）")
    tpl = Path(__file__).resolve().parent.parent / "assets" / "change"
    for f in ("proposal.md", "design.md", "tasks.md"):
        text = read(tpl / f).replace("{{change}}", args.change)
        write(cdir / f, text)
    # 记录创建时主规格的基线哈希：归档前若同一条需求被其他变更改过，validate/sync 会拦住
    write_basis(cdir, root)
    print(f"已创建 {cdir}")
    print("按 需求 → 设计 → 任务 的顺序填写，每一步和用户确认后再进入下一步。")


def cmd_list(args):
    root = require_root()
    print("主规格 (specs/):")
    caps = sorted(p.name for p in (root / "specs").iterdir() if p.is_dir()) if (root / "specs").exists() else []
    for c in caps:
        n = len(find_blocks(read(root / "specs" / c / "spec.md")))
        print(f"  - {c}  ({n} 条需求)")
    if not caps:
        print("  (空)")
    print("进行中的变更 (changes/):")
    found = False
    for d in sorted((root / "changes").iterdir()) if (root / "changes").exists() else []:
        if d.is_dir() and d.name != "archive":
            t = parse_tasks(read(d / "tasks.md"))
            done = sum(1 for x in t if x[0])
            print(f"  - {d.name}  任务 {done}/{len(t)}")
            found = True
    if not found:
        print("  (空)")


def cmd_status(args):
    root = require_root()
    names = [args.change] if args.change else [
        d.name for d in sorted((root / "changes").iterdir())
        if d.is_dir() and d.name != "archive"] if (root / "changes").exists() else []
    if not names:
        print("没有进行中的变更。")
    for n in names:
        cdir = change_dir(root, n)
        t = parse_tasks(read(cdir / "tasks.md"))
        errors, warns, _ = validate(cdir, root)
        print(f"[{n}] 任务 {sum(1 for x in t if x[0])}/{len(t)}  校验: {len(errors)} 错误, {len(warns)} 警告")
        for e in errors:
            print(f"  [x] {e}")
        for w in warns:
            print(f"  ! {w}")
    if args.change is None and docshare_bound(root):
        items = pending_docs(root)
        if items:
            print(f"待补推知识库（{len(items)} 篇）:")
            for p, t, c, _ in items:
                print(f"  ! [{c}] {t}  → links.{p}")
        stale = stale_docs(root)
        if stale:
            print(f"待刷新知识库（{len(stale)} 篇，已有文档但本地内容已变）:")
            for p, t, c, did, _ in stale:
                print(f"  ! [{c}] {t}  文档 {did}  → links.{p}")
    ops = read_pending_ops(root)
    if ops:
        print(f"未完成的外部操作（{len(ops)} 项，先查重复用再创建，完成后用 link 写回）:")
        for o in ops:
            key = f"（idempotency_key={o['idempotency_key']}）" if o.get("idempotency_key") else ""
            print(f"  ! {o.get('action')}  {o.get('path')}  {key}")


def cmd_validate(args):
    root = require_root()
    errors, warns, _ = validate(change_dir(root, args.change), root)
    for w in warns:
        print(f"  ! {w}")
    for e in errors:
        print(f"  [x] {e}")
    if errors:
        sys.exit(1)
    print("校验通过。")


def cmd_sync(args):
    sync(change_dir(require_root(), args.change), require_root(), args.force)


def cmd_archive(args):
    root = require_root()
    # 和 new 同一规则：否则 '../..' 这类名字会让 change_dir 命中 changes/ 之外的目录并被 move 进归档
    check_change_name(args.change)
    cdir = change_dir(root, args.change)
    t = parse_tasks(read(cdir / "tasks.md"))
    if t and not all(x[0] for x in t) and not args.force:
        sys.exit("仍有未完成任务，拒绝归档（可加 --force）。")
    # 先检查归档目标再 sync：否则目标冲突时主规格已合并而变更未归档，重跑会被"ADDED 已存在"卡死
    dest = root / "changes" / "archive" / f"{datetime.date.today().isoformat()}-{args.change}"
    if archived_change_exists(root, args.change):
        sys.exit(f"已有同名的归档变更 '{args.change}'，无法再次归档。请把变更目录改成新名字（如 {args.change}-2）后重试")
    dest.parent.mkdir(parents=True, exist_ok=True)
    sync(cdir, root, args.force)
    shutil.move(str(cdir), str(dest))
    print(f"已归档到 {dest}")


def cmd_check(args):
    root = require_root()
    specs = root / "specs"
    caps = [args.capability] if args.capability else sorted(
        p.name for p in specs.iterdir() if p.is_dir()) if specs.exists() else []
    bad = 0
    for c in caps:
        path = specs / c / "spec.md"
        if not path.exists():
            print(f"  [x] {c}: 主规格文件不存在 ({path})")
            bad += 1
            continue
        text = read(path)
        lines = text.splitlines(keepends=True)
        blocks = find_blocks(text)
        for name, (s, e) in blocks.items():
            if not SCEN_RE.search("".join(lines[s:e])):
                print(f"  [x] {c} / {name}: 没有场景")
                bad += 1
        print(f"{c}: {len(blocks)} 条需求")
    if not caps:
        print("没有主规格。")
    if bad:
        sys.exit(1)


# ---------------------------------------------------------------- 配置 / 导出
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)


def _scalar(v):
    """去掉行内注释与成对引号；空映射/空序列视为空字符串。"""
    v = v.strip()
    if not v or v.startswith(("#", "{}", "[]")):
        return ""
    if v[0] in "'\"":
        end = v.find(v[0], 1)
        return v[1:end] if end > 0 else v
    return v.split(" #", 1)[0].rstrip()


def _inline_map(v):
    """递归解析 `{a: 1, b: {c: x}}` 形式的单行映射（逗号只在花括号深度 0 处切分）。"""
    out, depth, buf = {}, 0, []
    parts = []
    for ch in v.strip()[1:-1]:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    for part in parts:
        if ":" not in part:
            continue
        k, _, val = part.partition(":")
        val = val.strip()
        if not k.strip():
            continue
        out[k.strip()] = _inline_map(val) if val.startswith("{") else _scalar(val)
    return out


def _cut_comment(v):
    """去掉不在引号/花括号内的行内注释（` # ...`）。"""
    quote, depth = "", 0
    for i, ch in enumerate(v):
        if quote:
            if ch == quote:
                quote = ""
        elif ch in "'\"":
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif ch == "#" and depth <= 0 and (i == 0 or v[i - 1] in " \t"):
            return v[:i]
    return v


def load_config(root):
    """按缩进读取 config.yaml：支持任意层级的 key: value、空节点、行内 `{k: v}`、行内注释与引号。
    不处理列表与多行字符串（模板里没有）。"""
    cfg = {}
    stack = [(-1, cfg)]
    empty = []  # 值为空的键：(父节点, 键, 节点)。没有子块的要还原成 ""，而不是 {}
    for raw in read(root / "config.yaml").splitlines():
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        key, _, val = line.strip().partition(":")
        val = _cut_comment(val).strip()
        while stack and stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1]
        if val.startswith("{"):
            parent[key.strip()] = _inline_map(val)
        elif _scalar(val) != "":
            parent[key.strip()] = _scalar(val)
        else:
            node = {}
            parent[key.strip()] = node
            empty.append((parent, key.strip(), node))
            stack.append((indent, node))
    for parent, key, node in empty:
        # 叶子且没有子块：`name:` 读成 ""。这些键本来就是分组，为空时仍应是 {}（调用方要遍历/往里写）
        if not node and key not in CONFIG_GROUPS and parent.get(key) is node:
            parent[key] = ""
    return cfg


CONFIG_GROUPS = ("project", "links", "changes", "specs", "steering", "docshare_categories", "tpad_states")


CHANGE_TYPES = (("fix-", "Bug 修复"), ("add-", "功能"), ("change-", "调整"), ("remove-", "删除"))


def change_type(name):
    for prefix, label in CHANGE_TYPES:
        if name.startswith(prefix):
            return label
    return "功能"


def strip_h1(text):
    """去掉首个一级标题，避免导出的合并文档出现多个 H1。"""
    lines = text.splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    return "\n".join(lines)


# 模板脚手架行：标题、空勾选框、仅编号的勾选框、纯加粗标签
SCAFFOLD_RE = re.compile(
    r"^\s*(?:#{1,6}\s.*|[-*]\s*(?:\[[ xX]\]\s*\d+(?:\.\d+)*|\[[ xX]\])?\s*|\*\*[^*]+\*\*:?\s*)$")


def has_content(text):
    """去掉 HTML 注释与脚手架行后是否还有实际内容；模板文件只有注释和占位，视为未填写。"""
    return any(l.strip() and not SCAFFOLD_RE.match(l) for l in clean_md(text).splitlines())


def clean_md(text):
    """导出用：去首个 H1 与 HTML 注释（模板里的填写说明不应出现在知识库）。
    先去注释再找 H1，否则首行是注释时 H1 会被漏掉。"""
    return strip_h1(HTML_COMMENT_RE.sub("", text).lstrip()).strip()


def find_change(root, name):
    """返回 (目录, 归档日期或 None)。进行中与已归档都能找到。
    归档目录名形如 YYYY-MM-DD-<change>，必须整体精确匹配：'login' 不能命中 '...-add-login'。"""
    active = root / "changes" / name
    if active.is_dir():
        return active, None
    archive = root / "changes" / "archive"
    if archive.exists():
        for d in sorted(archive.iterdir()):
            m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})-(.+)", d.name)
            if d.is_dir() and m and m.group(2) == name:
                return d, m.group(1)
    sys.exit(f"变更不存在（进行中或归档中都没有）: {name}")


def render_change(root, name, with_specs=False):
    """变更文档（提案/设计/任务/增量）。返回 (文本, 归档日期或 None)。

    归档后只列出涉及的主规格及其知识库文档 ID，不内嵌全文：主规格有独立文档
    （export-spec），内嵌会让多 capability 的变更记录成倍膨胀，且随主规格更新而过期。
    with_specs=True 时内嵌合并后的主规格全文（自包含导出用）。
    """
    cdir, archived = find_change(root, name)
    cfg = load_config(root).get("project", {})
    out = [f"# 变更: {name}", ""]
    meta = [f"类型: {change_type(name)}"]
    if cfg.get("name"):
        meta.append(f"项目: {cfg['name']}")
    meta.append(f"归档日期: {archived}" if archived else "状态: 进行中")
    out.append("> " + " · ".join(meta))
    out.append("")

    def section(title, fname, optional=False):
        text = read(cdir / fname)
        if not has_content(text):
            if optional:
                return
            text = "(未填写)\n"
        out.append(f"## {title}")
        out.append("")
        out.append(clean_md(text))
        out.append("")

    section("提案", "proposal.md")
    section("设计", "design.md", optional=True)
    section("任务", "tasks.md")
    for df in delta_files(cdir):
        out.append(f"## 规格增量: {df.parent.name}")
        out.append("")
        out.append(clean_md(read(df)))
        out.append("")
    caps = sorted({df.parent.name for df in delta_files(cdir)})
    if not archived or not caps:
        return "\n".join(out).rstrip() + "\n", archived
    if with_specs:
        for cap in caps:
            main = read(root / "specs" / cap / "spec.md")
            if main.strip():
                out.append(f"## 合并后的主规格: {cap}")
                out.append("")
                out.append(clean_md(main))
                out.append("")
    else:
        links = load_config(root).get("links", {})
        out.append("## 涉及的主规格")
        out.append("")
        out.append("合并后的完整主规格见知识库中对应文档：")
        out.append("")
        for cap in caps:
            doc = doc_id_of(links, "specs", cap)
            out.append(f"- {cap}（文档 ID {doc}）" if doc is not None else f"- {cap}")
        out.append("")
    return "\n".join(out).rstrip() + "\n", archived


def cmd_export_change(args):
    print(render_change(require_root(), args.change, args.with_specs)[0], end="")


def render_spec(root, capability):
    path = root / "specs" / capability / "spec.md"
    if not path.exists():
        sys.exit(f"主规格不存在: {path}")
    cfg = load_config(root).get("project", {})
    head = [f"# 规格: {capability}", ""]
    meta = []
    if cfg.get("name"):
        meta.append(f"项目: {cfg['name']}")
    meta.append(f"需求: {len(find_blocks(read(path)))} 条")
    head.append("> " + " · ".join(meta))
    head.append("")
    # 主规格自身的 H1 去掉，否则文档里出现两个一级标题
    return "\n".join(head) + clean_md(read(path)) + "\n"


def cmd_export_spec(args):
    print(render_spec(require_root(), args.capability), end="")


STEERING_LABEL = {"product": "产品", "tech": "技术", "structure": "结构"}


def has_doc(links, section, key):
    """links.<section>.<key> 下是否已有文档 ID（只有 work_item 没有 doc 不算）。"""
    entry = (links.get(section) or {}).get(key)
    return isinstance(entry, dict) and bool(str(entry.get("doc", "")).strip())


def doc_id_of(links, section, key):
    """links.<section>.<key>.doc 的正整数 ID，没有则 None。"""
    entry = (links.get(section) or {}).get(key)
    return _int(entry.get("doc")) if isinstance(entry, dict) else None


def docshare_bound(root):
    return bool(str(load_config(root).get("project", {}).get("docshare_project_id", "")).strip())


def _doc_meta(root, section, key):
    """(标题, 分类键, 正文) —— 与推送规则同一套判定；不该推送的对象返回 None。"""
    if section == "steering":
        text = read(root / "steering" / f"{key}.md")
        if not has_content(text):
            return None
        title = f"约定: {STEERING_LABEL.get(key, key)}"
        return title, "steering", f"# {title}\n\n{clean_md(text)}"
    if section == "specs":
        path = root / "specs" / key / "spec.md"
        if not path.exists() or not find_blocks(read(path)):
            return None
        return f"规格: {key}", "spec", render_spec(root, key)
    if not ((root / "changes" / key).is_dir() or archived_change_exists(root, key)):
        return None
    _, archived = find_change(root, key)
    if not archived:
        return None  # 进行中的变更不推
    text, _ = render_change(root, key)
    cat = "bug" if key.startswith("fix-") else "change"
    return f"变更: {key}（{archived}）", cat, text


def pending_docs(root):
    """知识库里应有、但 links 里还没有文档 ID 的对象。
    返回 [(links 路径, 标题, 分类键, 正文)]；变更记录只算已归档的（进行中的不推）。"""
    links = load_config(root).get("links", {})
    out = []
    sdir = root / "steering"
    for f in sorted(sdir.glob("*.md")) if sdir.exists() else []:
        if has_doc(links, "steering", f.stem):
            continue
        meta = _doc_meta(root, "steering", f.stem)
        if meta:
            out.append((f"steering.{f.stem}", *meta))
    specs = root / "specs"
    for d in sorted(specs.iterdir()) if specs.exists() else []:
        if not (d.is_dir() and not has_doc(links, "specs", d.name)):
            continue
        meta = _doc_meta(root, "specs", d.name)
        if meta:
            out.append((f"specs.{d.name}", *meta))
    adir = root / "changes" / "archive"
    for d in sorted(adir.iterdir()) if adir.exists() else []:
        m = re.fullmatch(r"\d{4}-\d{2}-\d{2}-(.+)", d.name)
        if not (d.is_dir() and m) or has_doc(links, "changes", m.group(1)):
            continue
        meta = _doc_meta(root, "changes", m.group(1))
        if meta:
            out.append((f"changes.{m.group(1)}", *meta))
    return out


def stale_docs(root):
    """links 里已有文档 ID、但记录的内容哈希（doc_hash）与当前导出内容不一致 → 待刷新。
    老链接没记过 doc_hash 的无法判定，跳过。返回 [(links 路径, 标题, 分类键, 文档 ID, 正文)]。"""
    links = load_config(root).get("links", {})
    out = []
    for section in ("steering", "specs", "changes"):
        for key, entry in sorted((links.get(section) or {}).items()):
            if not isinstance(entry, dict):
                continue
            did = _int(entry.get("doc"))
            stored = str(entry.get("doc_hash", "")).strip()
            if did is None or not stored:
                continue
            meta = _doc_meta(root, section, key)
            if meta and block_hash(meta[2]) != stored:
                out.append((f"{section}.{key}", meta[0], meta[1], did, meta[2]))
    return out


def _int(v):
    try:
        n = int(str(v).strip())
        return n if n > 0 else None
    except (TypeError, ValueError):
        return None


def cmd_pending(args):
    root = require_root()
    proj = load_config(root).get("project", {})
    if not docshare_bound(root):
        # 未绑定知识库时没有"待补推"的概念；--json 仍输出合法 JSON，避免调用方解析失败
        if args.json:
            print("[]")
            print("project.docshare_project_id 未绑定，无可推送目标", file=sys.stderr)
        else:
            print("未绑定知识库（project.docshare_project_id 为空），无需补推。")
        return
    items = pending_docs(root)
    stale = stale_docs(root)
    if args.json:
        cats = proj.get("docshare_categories", {})
        # create 与 update 两类都可能缺分类，告警要覆盖两者
        missing = sorted({t[2] for t in items + stale if _int(cats.get(t[2])) is None})
        for c in missing:
            print(f"project.docshare_categories.{c} 未绑定，该类文档将不带分类", file=sys.stderr)
        j = [{"link": p, "title": t, "category": c,
              "project_id": _int(proj.get("docshare_project_id")), "category_id": _int(cats.get(c)),
              "doc_id": None, "mode": "create", "content": body}
             for p, t, c, body in items]
        j += [{"link": p, "title": t, "category": c,
               "project_id": _int(proj.get("docshare_project_id")), "category_id": _int(cats.get(c)),
               "doc_id": did, "mode": "update", "content": body}
              for p, t, c, did, body in stale]
        print(json.dumps(j, ensure_ascii=False, indent=2))
        if stale:
            print("mode=update 的文档推送成功后，也要执行 link <link> <doc_id>（ID 不变）刷新 doc_hash，"
                  "否则会一直显示待刷新", file=sys.stderr)
        return
    if not items and not stale:
        print("知识库已同步：没有待补推或待刷新的文档。")
        return
    if items:
        print(f"待补推知识库（{len(items)} 篇，mode=create）:")
        for p, t, c, _ in items:
            print(f"  ! [{c}] {t}  → links.{p}")
    if stale:
        print(f"待刷新知识库（{len(stale)} 篇，已有文档但本地内容已变，mode=update）:")
        for p, t, c, did, _ in stale:
            print(f"  ! [{c}] {t}  文档 {did}  → links.{p}")

def _dump_inline(d):
    return "{" + ", ".join(
        f"{k}: {_dump_inline(v) if isinstance(v, dict) else v}" for k, v in d.items()) + "}"


# ---------------------------------------------------------------- 外部操作计划 / 未完成标记
MIRROR_MARKER = "<!-- think-spec 镜像，修改请走 think-spec-proposal -->"
PENDING_OPS_NAME = ".pending_ops.json"


def pending_ops_path(root):
    return root / PENDING_OPS_NAME


def read_pending_ops(root):
    p = pending_ops_path(root)
    if not p.exists():
        return []
    try:
        data = json.loads(read(p) or "[]")
        return data if isinstance(data, list) else []
    except ValueError:
        return []


def write_pending_ops(root, ops):
    p = pending_ops_path(root)
    if ops:
        write(p, json.dumps(ops, ensure_ascii=False, indent=1) + "\n")
    elif p.exists():
        p.unlink()


def _ops_key(path, action):
    return f"{path}|{action}"


def mark_pending_op(root, path, action, **detail):
    """plan 在发起 create 类外部操作前登记：会话中断后 status 能据此提示查重补收尾。"""
    ops = read_pending_ops(root)
    key = _ops_key(path, action)
    ops = [o for o in ops if _ops_key(o.get("path", ""), o.get("action", "")) != key]
    ops.append({"path": path, "action": action, **detail})
    write_pending_ops(root, ops)


def clear_pending_op(root, path, field):
    """link 写回成功后清除对应标记：doc 清 create_doc，work_item/version 清 create_work_item。"""
    actions = ("create_doc",) if field == "doc" else ("create_work_item",)
    ops = [o for o in read_pending_ops(root)
           if not (o.get("path") == path and o.get("action") in actions)]
    write_pending_ops(root, ops)


def _acceptance_lines(text):
    """proposal 里的验收标准勾选项（保留勾选状态）。"""
    return [f"- [{'x' if m.group(1).lower() == 'x' else ' '}] {m.group(2)}"
            for m in re.finditer(r"^-\s*\[([ xX])\]\s*(.+?)\s*$", text, re.M)]


def _scenario_titles(cdir):
    return [m.group(1) for f in delta_files(cdir)
            for m in re.finditer(r"^#### Scenario:\s*(.+?)\s*$", read(f), re.M)]


def _work_item_type(change):
    return "bug" if change.startswith("fix-") else "requirement"


def render_mirror_description(root, change):
    """think-tpad 工作项的只读镜像描述骨架。摘要/现象由 AI 补写后原样传给 MCP；
    其余小节机械生成，保证镜像标记与结构每次一致（漂移检测依赖它）。"""
    cdir, _ = find_change(root, change)
    caps = sorted({f.parent.name for f in delta_files(cdir)})
    scen = _scenario_titles(cdir)
    acc = _acceptance_lines(read(cdir / "proposal.md"))
    out = []
    if _work_item_type(change) == "bug":
        out.append("【现象】(AI 补 1-2 句：用户报告的问题)")
        out.append("【期望行为】" + ("；".join(scen) if scen else "(AI 补：增量中 MODIFIED/ADDED 场景的期望)"))
    else:
        out.append("【摘要】(AI 补 1-2 句：proposal 的为什么 + 目标)")
        out.append("【验收标准】")
        out.extend(acc if acc else ["(AI 从 proposal 验收标准逐条搬入，保留勾选状态)"])
        out.append("【场景】" + ("；".join(scen) if scen else "(无)"))
    out.append("【涉及能力】" + ("、".join(caps) if caps else "(无)"))
    out.append(f"【规格路径】.think-spec/changes/{change}/")
    out.append(MIRROR_MARKER)
    return "\n".join(out)


def _plan_work_item(root, change):
    cfg = load_config(root)
    links = cfg.get("links", {})
    entry = (links.get("changes") or {}).get(change) or {}
    wid = _int(entry.get("work_item"))
    user_id = _int((cfg.get("project") or {}).get("tpad_user_id"))
    plan = {
        "action": "tpad_create_work_item" if wid is None else "tpad_update_work_item",
        "link_path": f"changes.{change}",
        "change": change,
        "type": _work_item_type(change),
        "title": change,
        "description_format": "markdown",
        "description": render_mirror_description(root, change),
        "mirror_marker": MIRROR_MARKER,
        "search_query": change,
        "idempotency_key": f"think-spec-{change}-work-item",
        "existing_work_item": wid,
        "last_known_version": _int(entry.get("version")),
        "assignee_id": user_id,
        "verifier_id": user_id,
        "note": "existing_work_item 非空则禁止 create，改走 update（先 tpad_get_work_item 取最新 "
                "version 并核对 description 含 mirror_marker，不含说明被人工改过，停下问用户）；"
                "为空则先按 search_query 用 tpad_list_work_items 查重复用，再带 idempotency_key 创建，"
                "成功后立刻 link <link_path> <ID> --field work_item",
    }
    return plan


def _plan_change_doc(root, change):
    cfg = load_config(root)
    proj = cfg.get("project", {})
    links = cfg.get("links", {})
    text, archived = render_change(root, change)
    if not archived:
        # 与 pending/_doc_meta 同一规则：进行中的变更不推知识库，也不登记未完成操作
        return {"link_path": f"changes.{change}", "action": "skip",
                "reason": "进行中的变更不推送知识库；归档后用 pending --json 取内容补推"}
    entry = (links.get("changes") or {}).get(change) or {}
    did = _int(entry.get("doc"))
    cat = "bug" if change.startswith("fix-") else "change"
    cats = proj.get("docshare_categories", {})
    return {
        "action": "docshare_create_doc" if did is None else "docshare_update_doc",
        "link_path": f"changes.{change}",
        "title": f"变更: {change}（{archived}）",
        "category": cat,
        "project_id": _int(proj.get("docshare_project_id")),
        "category_id": _int(cats.get(cat)),
        "existing_doc": did,
        "content": text,
        "post_action": None if did is None else "推送成功后执行 link <link_path> <existing_doc> 刷新 doc_hash，否则会一直显示待刷新",
        "note": "existing_doc 非空用 docshare_update_doc；为空先 docshare_list_docs 按标题查重，"
                "再创建并立刻 link <link_path> <文档ID>",
    }


def _plan_spec_doc(root, capability):
    cfg = load_config(root)
    proj = cfg.get("project", {})
    links = cfg.get("links", {})
    entry = (links.get("specs") or {}).get(capability) or {}
    did = _int(entry.get("doc"))
    cats = proj.get("docshare_categories", {})
    return {
        "action": "docshare_create_doc" if did is None else "docshare_update_doc",
        "link_path": f"specs.{capability}",
        "title": f"规格: {capability}",
        "category": "spec",
        "project_id": _int(proj.get("docshare_project_id")),
        "category_id": _int(cats.get("spec")),
        "existing_doc": did,
        "content": render_spec(root, capability),
        "post_action": None if did is None else "推送成功后执行 link <link_path> <existing_doc> 刷新 doc_hash，否则会一直显示待刷新",
        "note": "existing_doc 非空用 docshare_update_doc；为空先按标题查重再创建，成功后 link 写回",
    }


def cmd_plan(args):
    root = require_root()
    if args.clear:
        if args.spec:
            path = f"specs.{args.spec}"
        elif args.change:
            path = f"changes.{args.change}"
        else:
            sys.exit("plan --clear 需要 <change> 或 --spec <capability>")
        ops = [o for o in read_pending_ops(root) if o.get("path") != path]
        write_pending_ops(root, ops)
        print(f"已清除 {path} 的未完成外部操作标记。")
        return
    if args.spec and args.change:
        sys.exit("plan 的 <change> 与 --spec <capability> 只能给一个")
    if not args.spec and not args.change:
        sys.exit("plan 需要 <change>，或 --spec <capability>")
    out = {}
    if args.spec:
        out["spec_doc"] = _plan_spec_doc(root, args.spec)
        if out["spec_doc"]["existing_doc"] is None:
            _mark(args, root, f"specs.{args.spec}", "create_doc", title=out["spec_doc"]["title"])
    else:
        change = args.change
        check_change_name(change)
        find_change(root, change)  # 校验存在
        if args.action in ("work-item", "all"):
            out["work_item"] = _plan_work_item(root, change)
            if out["work_item"]["existing_work_item"] is None:
                _mark(args, root, f"changes.{change}", "create_work_item",
                      idempotency_key=out["work_item"]["idempotency_key"], search_query=change)
        if args.action in ("doc", "all"):
            out["change_doc"] = _plan_change_doc(root, change)
            if out["change_doc"]["action"] == "docshare_create_doc":
                _mark(args, root, f"changes.{change}", "create_doc", title=out["change_doc"]["title"])
    print(json.dumps(out, ensure_ascii=False, indent=2))


def _mark(args, root, path, action, **detail):
    """只在 --mark 时登记未完成操作：plan 多数时候是只读查询，登记了却没发起 create 会误报。"""
    if args.mark:
        mark_pending_op(root, path, action, **detail)


LINK_NAME_RE = re.compile(r"[a-z0-9][a-z0-9_-]*")


def archived_change_exists(root, name):
    adir = root / "changes" / "archive"
    return adir.exists() and any(
        d.is_dir() and re.fullmatch(rf"\d{{4}}-\d{{2}}-\d{{2}}-{re.escape(name)}", d.name) for d in adir.iterdir())


def _link_target_exists(root, section, key):
    if section == "changes":
        return (root / "changes" / key).is_dir() or archived_change_exists(root, key)
    if section == "specs":
        return (root / "specs" / key / "spec.md").exists()
    return (root / "steering" / f"{key}.md").exists()


def set_link(root, path, value, field="doc"):
    """把 ID 写进 links.<section>.<key>.<field>（doc / work_item / version），只改对应那一行，
    其余行、行尾注释、换行符（LF/CRLF）与 BOM 原样保留。
    field=doc 时自动附带当前导出内容的 doc_hash，供 pending 检测文档过期。"""
    section, _, key = path.partition(".")
    if section not in ("changes", "specs", "steering") or not key or "." in key:
        sys.exit("links 路径须为 changes.<变更名> / specs.<capability> / steering.<名>")
    if field not in ("doc", "work_item", "version"):
        sys.exit("--field 只能是 doc、work_item 或 version")
    if not LINK_NAME_RE.fullmatch(key):
        sys.exit(f"名称非法: '{key}'。只能使用小写字母、数字、'-'、'_'，且以字母或数字开头")
    if _int(value) is None:
        sys.exit(f"ID 必须是正整数: {value}")
    if not _link_target_exists(root, section, key):
        sys.exit(f"{section}.{key} 对应的对象不存在，拒绝写入悬空链接")
    extra = None
    if field == "doc":
        meta = _doc_meta(root, section, key)
        if meta:
            extra = ("doc_hash", block_hash(meta[2]))
    p = root / "config.yaml"
    raw = p.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    nl = "\r\n" if b"\r\n" in raw else "\n"
    lines = raw.decode("utf-8-sig").splitlines()
    in_links, links_indent = False, 0

    def save():
        data = (nl.join(lines) + nl).encode("utf-8")
        p.write_bytes((b"\xef\xbb\xbf" if bom else b"") + data)

    def rewrite(i, k, m, trail):
        cur = lines[i].rstrip()
        indent = cur[:len(cur) - len(cur.lstrip())]
        lines[i] = f"{indent}{k}: {_dump_inline(m)}{trail}"

    def split_trail(v):
        cut = _cut_comment(v)
        trail = v[len(cut):].rstrip()
        return cut.strip(), (("   " + trail) if trail else "")

    def apply(m):
        m[field] = str(value)
        if extra:
            m[extra[0]] = extra[1]
        return m

    for i, ln in enumerate(lines):
        line = ln.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        if in_links and indent <= links_indent:
            break
        if not in_links:
            if line.strip() == "links:":
                in_links, links_indent = True, indent
            continue
        k, _, v = line.strip().partition(":")
        if k.strip() != section:
            continue
        v, trail = split_trail(v)
        if v.startswith("{"):
            m = _inline_map(v)
            entry = m.get(key)
            m[key] = apply(dict(entry) if isinstance(entry, dict) else {})
            rewrite(i, k.strip(), m, trail)
            save()
            return
        if v == "":
            for j in range(i + 1, len(lines)):
                sub = lines[j].rstrip()
                if not sub.strip() or sub.lstrip().startswith("#"):
                    continue
                if len(sub) - len(sub.lstrip()) <= indent:
                    break
                sk, _, sv = sub.strip().partition(":")
                if sk.strip() != key:
                    continue
                sv, strail = split_trail(sv)
                m = apply(_inline_map(sv) if sv.startswith("{") else {})
                rewrite(j, key, m, strail)
                save()
                return
            lines.insert(i + 1, " " * (indent + 2) + f"{key}: {_dump_inline(apply({}))}")
            save()
            return
    sys.exit(f"config.yaml 的 links 段里没有 {section}，无法写回 {path}")


def cmd_link(args):
    root = require_root()
    set_link(root, args.path, args.doc, args.field)
    clear_pending_op(root, args.path, args.field)
    print(f"已写回 links.{args.path}.{args.field} = {args.doc}")

def main():
    # Windows 控制台可能是 GBK，禁止因个别字符编码失败而崩溃
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="think-spec CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init").set_defaults(fn=cmd_init)
    p = sub.add_parser("new"); p.add_argument("change"); p.set_defaults(fn=cmd_new)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    p = sub.add_parser("status"); p.add_argument("change", nargs="?"); p.set_defaults(fn=cmd_status)
    p = sub.add_parser("validate"); p.add_argument("change"); p.set_defaults(fn=cmd_validate)
    p = sub.add_parser("sync"); p.add_argument("change"); p.add_argument("--force", action="store_true"); p.set_defaults(fn=cmd_sync)
    p = sub.add_parser("archive"); p.add_argument("change"); p.add_argument("--force", action="store_true"); p.set_defaults(fn=cmd_archive)
    p = sub.add_parser("check"); p.add_argument("capability", nargs="?"); p.set_defaults(fn=cmd_check)
    p = sub.add_parser("export"); p.add_argument("change"); p.add_argument("--with-specs", action="store_true")
    p.set_defaults(fn=cmd_export_change)
    p = sub.add_parser("export-spec"); p.add_argument("capability"); p.set_defaults(fn=cmd_export_spec)
    p = sub.add_parser("pending"); p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_pending)
    p = sub.add_parser("link"); p.add_argument("path"); p.add_argument("doc", type=int)
    p.add_argument("--field", default="doc", choices=("doc", "work_item", "version")); p.set_defaults(fn=cmd_link)
    p = sub.add_parser("plan"); p.add_argument("change", nargs="?")
    p.add_argument("--action", default="all", choices=("work-item", "doc", "all"))
    p.add_argument("--spec"); p.add_argument("--clear", action="store_true")
    p.add_argument("--mark", action="store_true", help="登记未完成操作（仅在真正发起 create 前使用）")
    p.set_defaults(fn=cmd_plan)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
