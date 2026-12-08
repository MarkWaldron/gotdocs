"""Auto-drafted docs: the `feature` type, the templates, and the draft workflow.

The drafting itself is Claude following .claude/skills/gotdocs-draft/SKILL.md
inside .github/workflows/gotdocs-draft.yml. What can be tested without a model
is tested here: the type the drafts are written as, the templates they are
scaffolded from, and the shell that decides which of Claude's changes may reach
a pull request.
"""

import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest

try:
    from . import support
    from .test_workflow import step_script
except ImportError:
    import support
    from test_workflow import step_script
from tools.gotdocs import cli
from tools.gotdocs import config as config_module
from tools.gotdocs import index as index_module

DRAFT_WORKFLOW = ".github/workflows/gotdocs-draft.yml"
DRAFT_SKILL = ".claude/skills/gotdocs-draft/SKILL.md"
STEP_GUARD = "Keep only document changes"
STEP_DRAFT = "Draft the documents"
FEATURE_TEMPLATE = ".gotdocs/templates/feature.md"
RUNBOOK_TEMPLATE = ".gotdocs/templates/runbook.md"
ROOTS = ["features", "docs", "runbooks"]


def source(rel_path):
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    with io.open(os.path.join(root, rel_path), encoding="utf-8") as handle:
        return handle.read()


class FeatureTypeTestCase(support.TempRepoTestCase):
    def setUp(self):
        super().setUp()
        self.write_config(roots=ROOTS)

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(list(args) + ["--repo", self.root, "--no-color"], stdout=out, stderr=err)
        return code, out.getvalue(), err.getvalue()

    def vendor_template(self, rel_path):
        self.write(rel_path, source(rel_path))

    def test_features_is_a_default_root(self):
        self.assertEqual(config_module.DEFAULT_ROOTS[0], "features")
        self.assertIn("feature", index_module.DOC_TYPES)

    def test_new_feature_scaffolds_into_features(self):
        self.vendor_template(FEATURE_TEMPLATE)
        code, _, err = self.run_cli(
            "new", "feature", "bulk-export", "--title", "Bulk Export", "--covers", "src/export/**"
        )
        self.assertEqual(code, 0, err)
        text = self.read("features/bulk-export.md")
        self.assertIn("id: bulk-export", text)
        self.assertIn("type: feature", text)
        self.assertIn("title: Bulk Export", text)
        for heading in ("## What it does", "## How it works", "## Limits and expected behavior",
                        "## Common questions"):
            self.assertIn(heading, text)

    def test_feature_scaffold_lints_clean_and_indexes_first(self):
        self.vendor_template(FEATURE_TEMPLATE)
        self.write("docs/app.md", support.doc_text(doc_id="app", covers=["src/**"]))
        self.write("src/export/run.py", "pass\n")
        self.run_cli("new", "feature", "bulk-export", "--covers", "src/export/**")
        code, out, err = self.run_cli("lint")
        self.assertEqual(code, 0, out + err)
        index_module.write_index(self.root, self.config())
        index_md = self.read(".gotdocs/INDEX.md")
        self.assertIn("## feature", index_md)
        self.assertLess(index_md.index("## feature"), index_md.index("## doc"))

    def test_both_scaffolds_render_on_every_publish_target(self):
        self.vendor_template(FEATURE_TEMPLATE)
        self.vendor_template(RUNBOOK_TEMPLATE)
        self.run_cli("new", "feature", "bulk-export")
        self.run_cli("new", "runbook", "exports-never-arrive")
        code, out, err = self.run_cli("lint", "--portability")
        self.assertEqual(code, 0, out + err)
        self.assertNotIn("h1-count", out + err)

    def test_feature_without_vendored_template_uses_the_fallback(self):
        code, _, err = self.run_cli("new", "feature", "bulk-export")
        self.assertEqual(code, 0, err)
        self.assertIn("type: feature", self.read("features/bulk-export.md"))
        code, out, err = self.run_cli("lint")
        self.assertEqual(code, 0, out + err)

    def test_a_feature_doc_goes_stale_like_any_other(self):
        self.write("features/bulk-export.md",
                   support.doc_text(doc_id="bulk-export", covers=["src/export/**"]).replace(
                       "type: doc", "type: feature"))
        self.write("src/export/run.py", "pass\n")
        index_module.write_index(self.root, self.config())
        self.commit("initial")
        self.write("src/export/run.py", "pass  # changed\n")
        self.add("src/export/run.py")
        code, out, _ = self.run_cli("check", "--staged", "--json", "--mode", "warn")
        payload = json.loads(out)
        stale = [f for f in payload.get("findings", []) if f.get("kind") == "stale"]
        self.assertEqual([f.get("doc_id") for f in stale], ["bulk-export"], out)


class TemplateShapeTestCase(unittest.TestCase):
    def test_runbook_puts_support_before_on_call(self):
        text = source(RUNBOOK_TEMPLATE)
        support_at = text.index("\n## Part 1 — For support")
        on_call_at = text.index("\n## Part 2 — For on-call engineers")
        self.assertLess(support_at, on_call_at)
        for heading in ("### What the customer reports", "### When to escalate to engineering"):
            self.assertLess(text.index(heading), on_call_at)
        for heading in ("### Investigate", "### Remediate", "### Verify resolved"):
            self.assertGreater(text.index(heading), on_call_at)

    def test_install_script_ships_the_draft_files(self):
        script = source("scripts/install-gotdocs.sh")
        for rel_path in (FEATURE_TEMPLATE, DRAFT_WORKFLOW, DRAFT_SKILL):
            self.assertIn(rel_path, script)
            source(rel_path)  # and the file it names exists


class DraftWorkflowShapeTestCase(unittest.TestCase):
    def setUp(self):
        self.workflow = source(DRAFT_WORKFLOW)

    def test_never_drafts_for_its_own_pull_requests(self):
        self.assertIn("!startsWith(github.event.pull_request.head.ref, 'gotdocs/drafts/')", self.workflow)
        self.assertIn('branch="gotdocs/drafts/pr-$PR_NUMBER"', self.workflow)

    def test_job_level_expressions_use_only_contexts_actions_allows_there(self):
        # The runner context does not exist at job level; using it there makes
        # GitHub reject the whole workflow file, so the job never runs at all.
        job_header = self.workflow.split("\n    steps:\n", 1)[0].split("\njobs:\n", 1)[1]
        self.assertNotIn("runner.", job_header)

    def test_only_merged_pull_requests_without_a_skip_label(self):
        self.assertIn("github.event.pull_request.merged == true", self.workflow)
        self.assertIn("'gotdocs-skip'", self.workflow)
        self.assertIn("'no-docs'", self.workflow)

    def test_claude_follows_the_skill_and_gets_no_unrestricted_shell(self):
        script = step_script(self.workflow, STEP_DRAFT)
        self.assertIn("--append-system-prompt-file .claude/skills/gotdocs-draft/SKILL.md", script)
        allowed = script.split('--allowedTools "', 1)[1].split('"', 1)[0].split(",")
        self.assertNotIn("Bash", allowed)
        self.assertTrue(all(not tool.startswith("Bash") or tool.startswith("Bash(") for tool in allowed))
        self.assertNotIn("Bash(git push *)", allowed)
        self.assertNotIn("Bash(git commit *)", allowed)

    def test_the_skill_names_the_templates_it_relies_on(self):
        skill = source(DRAFT_SKILL)
        self.assertIn("bin/gotdocs new feature", skill)
        self.assertIn("bin/gotdocs new runbook", skill)
        self.assertIn("TODO(confirm)", skill)


class GuardStepTestCase(support.VendoredRepoTestCase):
    """The step between Claude and the commit: only doc changes survive it."""

    def setUp(self):
        super().setUp()
        self.vendor()
        self.write_config(roots=ROOTS)
        self.write("docs/app.md", support.doc_text(doc_id="app", covers=["src/**"]))
        self.write("src/app.py", "print('v1')\n")
        self.commit("initial")
        cli.main(["index", "--repo", self.root, "--quiet"], stdout=io.StringIO(), stderr=io.StringIO())
        self.commit("index")
        self.script = step_script(source(DRAFT_WORKFLOW), STEP_GUARD)

    def run_guard(self):
        scratch = os.path.realpath(tempfile.mkdtemp(prefix="gotdocs-draft-ctx-"))
        self.addCleanup(shutil.rmtree, scratch, True)
        output = os.path.join(scratch, "github_output")
        env = self.shell_env(
            CTX=scratch,
            PR_NUMBER="7",
            GITHUB_OUTPUT=output,
            GITHUB_STEP_SUMMARY=os.path.join(scratch, "summary"),
        )
        with io.open(os.path.join(scratch, "summary.md"), "w", encoding="utf-8") as handle:
            handle.write("Internal only.\n")
        completed = subprocess.run(
            ["bash", "-e", "-c", self.script], cwd=self.root, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        log = completed.stdout.decode("utf-8", "replace")
        self.assertEqual(completed.returncode, 0, log)
        with io.open(output, encoding="utf-8") as handle:
            outputs = dict(line.rstrip("\n").split("=", 1) for line in handle if "=" in line)
        return outputs, log

    def test_doc_changes_are_kept_and_the_index_regenerated(self):
        feature = support.doc_text(doc_id="exports", covers=["src/**"]).replace("type: doc", "type: feature")
        self.write("features/exports.md", feature)
        outputs, log = self.run_guard()
        self.assertEqual(outputs.get("changed"), "true", log)
        self.assertEqual(outputs.get("lint"), "0", log)
        self.assertPathExists("features/exports.md")
        self.assertIn("exports", self.read(".gotdocs/INDEX.md"))

    def test_changes_outside_the_doc_roots_are_discarded(self):
        self.write("features/exports.md",
                   support.doc_text(doc_id="exports", covers=["src/**"]).replace("type: doc", "type: feature"))
        self.write("src/app.py", "print('tampered')\n")
        self.write(".github/workflows/evil.yml", "on: push\n")
        self.write(".gotdocs/config.json", "{}\n")
        outputs, log = self.run_guard()
        self.assertEqual(outputs.get("changed"), "true", log)
        self.assertEqual(self.read("src/app.py"), "print('v1')\n")
        self.assertFalse(os.path.exists(os.path.join(self.root, ".github", "workflows", "evil.yml")))
        self.assertIn("discarding a change outside the doc roots: src/app.py", log)
        self.assertIn('"roots"', self.read(".gotdocs/config.json"))

    def test_nothing_left_means_no_pull_request(self):
        self.write("src/app.py", "print('tampered')\n")
        outputs, log = self.run_guard()
        self.assertEqual(outputs.get("changed"), "false", log)
        self.assertEqual(self.git("status", "--porcelain").strip(), "")


if __name__ == "__main__":
    unittest.main()
