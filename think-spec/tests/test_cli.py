"""think-spec CLI 端到端回归。

运行：python -X utf8 -B think-spec/tests/test_cli.py
每个用例在 %TEMP% 下建一个临时项目，跑真实 CLI 子进程，结束后自动清理。
覆盖的多项目测试发现见仓库根目录 TEST-FINDINGS.md。
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "scripts" / "spec_cli.py"


def run(cwd, *args, only_stdout=False):
    r = subprocess.run([sys.executable, "-X", "utf8", "-B", str(CLI), *args], cwd=str(cwd),
                       capture_output=True, timeout=30, env={**os.environ, "PYTHONUTF8": "1"})
    out = (r.stdout if only_stdout else r.stdout + r.stderr).decode("utf-8", "replace").rstrip()
    return r.returncode, out


def w(path, text, nl="\n", bom=False):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes((b"\xef\xbb\xbf" if bom else b"") + text.replace("\n", nl).encode("utf-8"))


def r_(path):
    p = Path(path)
    return p.read_text(encoding="utf-8-sig") if p.exists() else ""


def req(n, scen=True):
    return (f"### Requirement: {n}\n系统应当{n}。\n"
            + ("\n#### Scenario: s\n- **WHEN** a\n- **THEN** b\n" if scen else "") + "\n")


def spec(cap, reqs):
    return f"# {cap}\n\n## Purpose\n说明。\n\n## Requirements\n\n" + "".join(req(n) for n in reqs)


class Base(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="ts_e2e_"))
        self.T = self.d / ".think-spec"
        c, _ = run(self.d, "init")
        self.assertEqual(c, 0, "init 失败")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def bind(self, pid="8"):
        t = r_(self.T / "config.yaml").replace("  docshare_project_id:", f"  docshare_project_id: {pid} #", 1)
        w(self.T / "config.yaml", t)

    def change(self, name, delta, cap="a", tasks="- [x] 1.1 x\n  - **Requirements**: {}\n", reqnames=""):
        run(self.d, "new", name)
        w(self.T / f"changes/{name}/proposal.md", "# p\n")
        w(self.T / f"changes/{name}/specs/{cap}/spec.md", delta)
        w(self.T / f"changes/{name}/tasks.md", tasks.format(reqnames))


class TestParallelConflict(Base):
    """T-09：并行变更触碰同一需求要警告。"""

    def test_warns_on_overlap(self):
        w(self.T / "specs/a/spec.md", spec("a", ["X", "Y"]))
        self.change("change-1", "## MODIFIED Requirements\n\n" + req("X"), reqnames="X")
        self.change("change-2", "## MODIFIED Requirements\n\n" + req("X"), reqnames="X")
        c, o = run(self.d, "validate", "change-1")
        self.assertIn("change-2", o)
        self.assertIn("覆盖", o)

    def test_no_warning_when_disjoint(self):
        w(self.T / "specs/a/spec.md", spec("a", ["X", "Y"]))
        self.change("change-1", "## MODIFIED Requirements\n\n" + req("X"), reqnames="X")
        self.change("change-3", "## MODIFIED Requirements\n\n" + req("Y"), reqnames="Y")
        c, o = run(self.d, "validate", "change-3")
        self.assertNotIn("也在修改", o)


class TestArchiveGuards(Base):
    """T-13：合并结果不能含无场景需求；T-03：同名变更。"""

    def test_rejects_no_scenario(self):
        w(self.T / "specs/a/spec.md", spec("a", ["X"]))
        self.change("fix-1", "## MODIFIED Requirements\n\n" + req("X", scen=False), reqnames="X")
        c, o = run(self.d, "archive", "fix-1")
        self.assertNotEqual(c, 0)
        self.assertIn("拒绝合并", o)
        self.assertIn("#### Scenario", r_(self.T / "specs/a/spec.md"), "主规格被破坏")
        self.assertTrue((self.T / "changes/fix-1").exists(), "变更目录应仍在进行中")

    def test_force_passes(self):
        w(self.T / "specs/a/spec.md", spec("a", ["X"]))
        self.change("fix-1", "## MODIFIED Requirements\n\n" + req("X", scen=False), reqnames="X")
        c, o = run(self.d, "archive", "fix-1", "--force")
        self.assertEqual(c, 0)

    def test_same_name_blocked_at_new(self):
        w(self.T / "specs/a/spec.md", spec("a", ["X"]))
        self.change("add-z", "## ADDED Requirements\n\n" + req("Z"), reqnames="Z")
        c, _ = run(self.d, "archive", "add-z")
        self.assertEqual(c, 0)
        c, o = run(self.d, "new", "add-z")
        self.assertNotEqual(c, 0)
        self.assertIn("同名", o)

    def test_rejects_path_traversal_name(self):
        """CR-P1：archive 不校验变更名时，'../x' 会把 changes/ 之外的目录 move 进归档。"""
        w(self.T / "specs/a/spec.md", spec("a", ["X"]))
        self.change("fix-1", "## MODIFIED Requirements\n\n" + req("X"), reqnames="X")
        outside = self.d / "outside"
        shutil.copytree(self.T / "changes/fix-1", outside)
        c, o = run(self.d, "archive", "../outside")
        self.assertNotEqual(c, 0)
        self.assertIn("变更名非法", o)
        self.assertTrue(outside.exists(), "changes/ 之外的目录不应被移动")
        self.assertFalse(any((self.T / "changes/archive").iterdir()), "归档目录应仍为空（init 会创建它）")
        # 合法名字不受影响
        c, o = run(self.d, "archive", "fix-1")
        self.assertEqual(c, 0)

    def test_sync_log_reports_skip_per_block(self):
        """CR-P2：已合并过的需求块应显示 skip，不能因为前一块真的改了就跟着显示 ok。"""
        main = ("# a\n\n## Purpose\np\n\n## Requirements\n\n"
                + req("X").replace(f"系统应当X。", "旧内容。") + req("Y"))
        w(self.T / "specs/a/spec.md", main)
        self.change("fix-1", "## MODIFIED Requirements\n\n" + req("X") + req("Y"), reqnames="X, Y")
        c, o = run(self.d, "sync", "fix-1")
        self.assertEqual(c, 0)
        self.assertRegex(o, r"\[ok\]\s+MODIFIED a / X")
        self.assertRegex(o, r"\[skip\]\s+MODIFIED a / Y")

    def test_prompts_purpose_and_empty_capability(self):
        self.change("add-n", "## ADDED Requirements\n\n" + req("N"), cap="newcap", reqnames="N")
        c, o = run(self.d, "archive", "add-n")
        self.assertEqual(c, 0)
        self.assertIn("待补充", o)
        w(self.T / "specs/gone/spec.md", spec("gone", ["G"]))
        self.change("remove-g", "## REMOVED Requirements\n\n### Requirement: G\n**Reason**: r\n**Migration**: m\n",
                    cap="gone", reqnames="G")
        c, o = run(self.d, "archive", "remove-g")
        self.assertIn("已没有任何需求", o)


class TestValidate(Base):
    """T-15 / T-16。"""

    def test_empty_section_is_error(self):
        w(self.T / "specs/a/spec.md", spec("a", ["X"]))
        self.change("change-e", "## ADDED Requirements\n", reqnames="X")
        c, o = run(self.d, "validate", "change-e")
        self.assertNotEqual(c, 0)
        self.assertIn("没有任何", o)

    def test_error_hints(self):
        self.change("change-l", "## added requirements\n\n" + req("N"), tasks="* [x] 1.1 x\n")
        c, o = run(self.d, "validate", "change-l")
        self.assertIn("区分大小写", o)
        self.assertIn("不支持 '*'", o)

    def test_template_placeholder_tasks_are_silent(self):
        """T-06：模板原样的空任务不算真任务，只有一条"没有已填写任务"的错误。"""
        run(self.d, "new", "change-t")
        w(self.T / "changes/change-t/proposal.md", "# p\n")
        w(self.T / "changes/change-t/specs/a/spec.md", "## ADDED Requirements\n\n" + req("N"))
        c, o = run(self.d, "validate", "change-t")
        self.assertNotEqual(c, 0)
        self.assertEqual(o.count("没有引用任何需求"), 0, "占位任务不应各发一条警告")
        self.assertIn("没有任何已填写", o)
        c, o = run(self.d, "status", "change-t")
        self.assertIn("任务 0/0", o)

    def test_task_with_title_but_no_ref_warns_once(self):
        run(self.d, "new", "change-t2")
        w(self.T / "changes/change-t2/proposal.md", "# p\n")
        w(self.T / "changes/change-t2/specs/a/spec.md", "## ADDED Requirements\n\n" + req("N"))
        w(self.T / "changes/change-t2/tasks.md", "- [ ] 1.1 真任务\n")
        c, o = run(self.d, "validate", "change-t2")
        self.assertEqual(o.count("没有引用任何需求"), 1)


class TestPendingAndLink(Base):
    """T-23 / T-20 / T-07 / T-08 / T-14 / T-24 / T-19。"""

    def test_pending_uses_doc_not_key(self):
        self.bind()
        w(self.T / "specs/a/spec.md", spec("a", ["X"]))
        t = re.sub(r"  changes: \{[^\n]*\}", "  changes: {add-q: {work_item: 6}}", r_(self.T / "config.yaml"))
        w(self.T / "config.yaml", t)
        self.change("add-q", "## ADDED Requirements\n\n" + req("Q"), reqnames="Q")
        run(self.d, "archive", "add-q")
        c, o = run(self.d, "pending")
        self.assertIn("变更: add-q", o)
        run(self.d, "link", "changes.add-q", "55")
        c, o = run(self.d, "pending")
        self.assertNotIn("变更: add-q", o)
        cfg = r_(self.T / "config.yaml")
        self.assertIn("work_item: 6", cfg)
        self.assertIn("doc: 55", cfg)

    def test_archived_record_lists_specs_instead_of_embedding(self):
        """归档后的变更记录不内嵌主规格全文（主规格有独立文档），只列 capability 与文档 ID。"""
        self.bind()
        w(self.T / "specs/a/spec.md", spec("a", ["X"]))
        run(self.d, "link", "specs.a", "170")
        self.change("change-2cap", "## ADDED Requirements\n\n" + req("Q"), reqnames="Q, R")
        w(self.T / "changes/change-2cap/specs/b/spec.md", "## ADDED Requirements\n\n" + req("R"))
        c, o = run(self.d, "export", "change-2cap", only_stdout=True)
        self.assertEqual(c, 0)
        self.assertNotIn("涉及的主规格", o)  # 进行中的变更没有可指向的主规格文档
        c, _ = run(self.d, "archive", "change-2cap")
        self.assertEqual(c, 0)
        c, o = run(self.d, "pending", "--json", only_stdout=True)
        rec = next(x for x in json.loads(o) if x["link"] == "changes.change-2cap")
        self.assertNotIn("## Purpose", rec["content"])
        self.assertIn("## 涉及的主规格", rec["content"])
        self.assertIn("- a（文档 ID 170）", rec["content"])
        self.assertIn("- b\n", rec["content"])  # 未写回文档 ID 的只列名字
        c, o = run(self.d, "export", "change-2cap", "--with-specs", only_stdout=True)
        self.assertIn("## 合并后的主规格: a", o)
        self.assertIn("## 合并后的主规格: b", o)

    def test_unbound_project(self):
        w(self.T / "specs/a/spec.md", spec("a", ["X"]))
        c, o = run(self.d, "pending")
        self.assertIn("未绑定", o)
        c, o = run(self.d, "pending", "--json", only_stdout=True)
        self.assertEqual(json.loads(o), [])
        c, o = run(self.d, "status")
        self.assertNotIn("待补推", o)

    def test_json_always_valid(self):
        self.bind()
        w(self.T / "specs/a/spec.md", spec("a", ["X"]))
        run(self.d, "link", "specs.a", "1")
        c, o = run(self.d, "pending", "--json", only_stdout=True)
        self.assertIsInstance(json.loads(o), list)

    def test_link_validation(self):
        w(self.T / "specs/a/spec.md", spec("a", ["X"]))
        for bad in (("specs.nope", "1"), ("changes.x y", "1"), ("specs.a", "-5"), ("specs.a", "0"), ("specs.A", "1")):
            c, _ = run(self.d, "link", *bad)
            self.assertNotEqual(c, 0, f"应拒绝: {bad}")
        c, _ = run(self.d, "link", "specs.a", "7")
        self.assertEqual(c, 0)
        c, _ = run(self.d, "link", "specs.a", "9", "--field", "work_item")
        self.assertEqual(c, 0)
        cfg = r_(self.T / "config.yaml")
        self.assertIn("doc: 7", cfg)
        self.assertIn("work_item: 9", cfg)

    def test_keeps_crlf_and_bom(self):
        w(self.T / "specs/a/spec.md", spec("a", ["X"]))
        w(self.T / "config.yaml", r_(self.T / "config.yaml"), nl="\r\n", bom=True)
        run(self.d, "link", "specs.a", "3")
        raw = (self.T / "config.yaml").read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(raw.count(b"\n"), raw.count(b"\r\n"))


class TestConfigParsing(Base):
    """T-18。"""

    def test_empty_leaf_is_empty_string(self):
        sys.path.insert(0, str(CLI.parent))
        import importlib.util
        s = importlib.util.spec_from_file_location("spec_cli_t", CLI)
        m = importlib.util.module_from_spec(s)
        s.loader.exec_module(m)
        p = m.load_config(self.T)["project"]
        self.assertEqual(p.get("docshare_project_id", "{}"), "", "空叶子键应读成空字符串")
        self.assertEqual(p.get("tpad_states"), {}, "分组键应保持空字典")


class TestHappyPath(Base):
    """既有行为不被破坏。"""

    def test_change_with_modified_and_added(self):
        self.bind()
        w(self.T / "specs/a/spec.md", spec("a", ["X", "Y"]))
        self.change("change-ok", "## MODIFIED Requirements\n\n" + req("X") + "## ADDED Requirements\n\n" + req("Z"),
                    reqnames="X, Z")
        c, _ = run(self.d, "validate", "change-ok")
        self.assertEqual(c, 0)
        c, o = run(self.d, "archive", "change-ok")
        self.assertEqual(c, 0, o)
        c, _ = run(self.d, "check")
        self.assertEqual(c, 0)
        c, o = run(self.d, "pending", "--json", only_stdout=True)
        j = json.loads(o)
        self.assertTrue(all(isinstance(x["project_id"], int) for x in j))


class TestBasisGuard(Base):
    """基线哈希：创建变更后主规格被别的归档改过，再合并会覆盖 → 阻断（T-09）。"""

    def _two(self):
        w(self.T / "specs/a/spec.md", spec("a", ["X"]))
        self.change("change-1", "## MODIFIED Requirements\n\n" + req("X").replace("系统应当X", "甲"), reqnames="X")
        self.change("change-2", "## MODIFIED Requirements\n\n" + req("X").replace("系统应当X", "乙"), reqnames="X")
        c, _ = run(self.d, "archive", "change-1")
        self.assertEqual(c, 0)

    def test_blocks_overwrite_after_other_archived(self):
        self._two()
        c, o = run(self.d, "validate", "change-2")
        self.assertNotEqual(c, 0)
        self.assertIn("基线偏离", o)
        c, _ = run(self.d, "archive", "change-2")
        self.assertNotEqual(c, 0)
        self.assertIn("甲", r_(self.T / "specs/a/spec.md"))
        self.assertNotIn("乙", r_(self.T / "specs/a/spec.md"))
        c, _ = run(self.d, "sync", "change-2", "--force")
        self.assertEqual(c, 0)
        self.assertIn("乙", r_(self.T / "specs/a/spec.md"))

    def test_resync_and_disjoint_do_not_misfire(self):
        w(self.T / "specs/a/spec.md", spec("a", ["X", "Y"]))
        self.change("change-1", "## MODIFIED Requirements\n\n" + req("X").replace("系统应当X", "甲"), reqnames="X")
        self.change("change-3", "## MODIFIED Requirements\n\n" + req("Y").replace("系统应当Y", "丙"), reqnames="Y")
        c, _ = run(self.d, "sync", "change-1")
        self.assertEqual(c, 0)
        c, _ = run(self.d, "sync", "change-1")
        self.assertEqual(c, 0, "重复 sync 不应误报基线偏离")
        c, o = run(self.d, "archive", "change-3")
        self.assertEqual(c, 0, o)

    def test_removed_blocked_when_changed_since_new(self):
        self._two()
        (self.T / "changes/change-2/.basis.json").unlink()
        self.change("remove-x", "## REMOVED Requirements\n\n### Requirement: X\n**Reason**: r\n**Migration**: m\n", reqnames="X")
        w(self.T / "changes/remove-x/.basis.json", json.dumps({"a": {"X": "stale"}}))
        c, o = run(self.d, "sync", "remove-x")
        self.assertNotEqual(c, 0)
        self.assertIn("基线偏离", o)

    def test_legacy_change_without_basis(self):
        w(self.T / "specs/a/spec.md", spec("a", ["X"]))
        self.change("legacy", "## MODIFIED Requirements\n\n" + req("X").replace("系统应当X", "甲"), reqnames="X")
        (self.T / "changes/legacy/.basis.json").unlink()
        c, _ = run(self.d, "sync", "legacy")
        self.assertEqual(c, 0)
        self.assertTrue((self.T / "changes/legacy/.basis.json").exists())


class TestPlan(Base):
    def test_work_item_plan(self):
        w(self.T / "specs/a/spec.md", spec("a", ["X"]))
        self.change("add-q", "## ADDED Requirements\n\n" + req("Q"), reqnames="Q")
        c, o = run(self.d, "plan", "add-q", "--action", "work-item", only_stdout=True)
        self.assertEqual(c, 0)
        j = json.loads(o)["work_item"]
        self.assertEqual(j["action"], "tpad_create_work_item")
        self.assertEqual(j["idempotency_key"], "think-spec-add-q-work-item")
        self.assertEqual(j["type"], "requirement")
        self.assertEqual(j["search_query"], "add-q")
        self.assertIn(j["mirror_marker"], j["description"])
        self.assertIn("【场景】s", j["description"])
        self.assertEqual(j["description_format"], "markdown")
        self.change("fix-q", "## MODIFIED Requirements\n\n" + req("X"), reqnames="X")
        c, o = run(self.d, "plan", "fix-q", "--action", "work-item", only_stdout=True)
        self.assertEqual(json.loads(o)["work_item"]["type"], "bug")

    def test_doc_plan_and_spec_plan(self):
        self.bind()
        w(self.T / "specs/a/spec.md", spec("a", ["X"]))
        self.change("add-q", "## ADDED Requirements\n\n" + req("Q"), reqnames="Q")
        c, _ = run(self.d, "archive", "add-q")
        self.assertEqual(c, 0)
        c, o = run(self.d, "plan", "add-q", "--action", "doc", only_stdout=True)
        j = json.loads(o)["change_doc"]
        self.assertEqual(j["action"], "docshare_create_doc")
        self.assertEqual(j["project_id"], 8)
        self.assertTrue(j["title"].startswith("变更: add-q"))
        c, o = run(self.d, "plan", "--spec", "a", only_stdout=True)
        j = json.loads(o)["spec_doc"]
        self.assertEqual(j["title"], "规格: a")
        self.assertIn("Purpose", j["content"])

    def test_pending_ops_marked_then_cleared_by_link(self):
        self.bind()
        w(self.T / "specs/a/spec.md", spec("a", ["X"]))
        self.change("add-q", "## ADDED Requirements\n\n" + req("Q"), reqnames="Q")
        # 进行中的变更不推知识库：plan 不得产出 create，也不登记
        c, o = run(self.d, "plan", "add-q", "--mark", only_stdout=True)
        j = json.loads(o)
        self.assertEqual(j["change_doc"]["action"], "skip")
        self.assertEqual([o["action"] for o in json.loads(r_(self.T / ".pending_ops.json"))], ["create_work_item"])
        run(self.d, "plan", "add-q", "--clear")
        c, _ = run(self.d, "archive", "add-q")
        self.assertEqual(c, 0)
        # 不带 --mark 的 plan 是只读查询：不登记，避免放弃后 status 一直误报
        run(self.d, "plan", "add-q")
        self.assertFalse((self.T / ".pending_ops.json").exists())
        run(self.d, "plan", "add-q", "--mark")
        ops = json.loads(r_(self.T / ".pending_ops.json"))
        self.assertEqual({o["action"] for o in ops}, {"create_work_item", "create_doc"})
        c, o = run(self.d, "status")
        self.assertIn("未完成的外部操作", o)
        self.assertIn("think-spec-add-q-work-item", o)
        run(self.d, "link", "changes.add-q", "5", "--field", "work_item")
        run(self.d, "link", "changes.add-q", "3", "--field", "version")
        c, o = run(self.d, "plan", "add-q", "--action", "work-item", only_stdout=True)
        j = json.loads(o)["work_item"]
        self.assertEqual(j["action"], "tpad_update_work_item")
        self.assertEqual((j["existing_work_item"], j["last_known_version"]), (5, 3))
        self.assertEqual([o["action"] for o in json.loads(r_(self.T / ".pending_ops.json"))], ["create_doc"])
        # 已有文档时 plan 给出 update + 重新 link 刷 doc_hash 的提示
        run(self.d, "link", "changes.add-q", "4")
        self.assertFalse((self.T / ".pending_ops.json").exists(), "doc 写回应清掉 create_doc 标记")
        c, o = run(self.d, "plan", "add-q", "--action", "doc", only_stdout=True)
        j = json.loads(o)["change_doc"]
        self.assertEqual((j["action"], j["existing_doc"]), ("docshare_update_doc", 4))
        self.assertIn("link", j["post_action"])

    def test_rejects_change_and_spec_together(self):
        c, o = run(self.d, "plan", "x", "--spec", "a")
        self.assertNotEqual(c, 0)
        self.assertIn("只能给一个", o)


class TestStaleDocs(Base):
    def test_stale_doc_detected_and_refreshed(self):
        self.bind()
        w(self.T / "specs/a/spec.md", spec("a", ["X"]))
        run(self.d, "link", "specs.a", "10")
        c, o = run(self.d, "pending", "--json", only_stdout=True)
        self.assertEqual(json.loads(o), [])
        w(self.T / "specs/a/spec.md", spec("a", ["X", "Y"]))
        c, o = run(self.d, "pending", "--json", only_stdout=True)
        rec = json.loads(o)[0]
        self.assertEqual((rec["mode"], rec["doc_id"], rec["link"]), ("update", 10, "specs.a"))
        c, o = run(self.d, "status")
        self.assertIn("待刷新", o)
        run(self.d, "link", "specs.a", "10")
        c, o = run(self.d, "pending", "--json", only_stdout=True)
        self.assertEqual(json.loads(o), [])


if __name__ == "__main__":
    unittest.main(verbosity=1)
