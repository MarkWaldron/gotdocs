---
id: auto-drafting
title: Auto-Drafted Feature Docs and Runbooks
type: doc
summary: How a merged pull request becomes a docs pull request - the gotdocs-draft workflow, the skill Claude follows, the feature and runbook templates, setup, and what keeps it safe.
covers:
  - .github/workflows/gotdocs-draft.yml
  - .claude/skills/gotdocs-draft/**
  - .gotdocs/templates/feature.md
  - .gotdocs/templates/runbook.md
owners: ["@mark"]
tags: [drafting, ci, claude, features, runbooks]
status: current
updated: 2026-12-08
verified_at: c580757
---

# Auto-Drafted Feature Docs and Runbooks

Teams that ship fast do not write the docs support needs. Gotdocs already notices
when a doc goes stale; this is the part that writes the first draft, so the work left
for a person is reviewing a pull request instead of starting from a blank page.

## What happens on merge

```text
feature PR merges into the default branch
        |
        v
.github/workflows/gotdocs-draft.yml   (job: draft docs)
        |  gathers into $RUNNER_TEMP/gotdocs-draft/:
        |    pr.json  pr.diff  changed-files.txt  check.json
        v
claude -p  with .claude/skills/gotdocs-draft/SKILL.md as its instructions
        |  writes features/<id>.md and runbooks/<id>.md (status: draft)
        |  edits or verifies the docs check.json reports stale
        v
guard step: throws away anything outside the doc roots (config and
            templates included),
            runs bin/gotdocs index and bin/gotdocs lint
        |
        v
branch gotdocs/drafts/pr-<n>  ->  pull request "Docs: <title> (#<n>)"
  labelled gotdocs-draft, assigned to and review requested from the PR author,
  linked from a comment on the original pull request
```

When Claude decides the change is internal only (refactor, CI, tests) and no doc
is stale, there is no pull request; the run's summary says why.

## The two documents

**Feature page** (`type: feature`, under `features/`, template
`.gotdocs/templates/feature.md`). Written for support and product people: what the
feature does, who can use it, how it works from the customer's side, limits and
expected behavior, common questions with paste-ready answers. No code names in the
body. Engineers should find it accurate, but it is not written for them.

**Runbook** (`type: runbook`, template `.gotdocs/templates/runbook.md`). One file,
two parts, in this order:

- *Part 1 — For support*: what the customer reports, what support can check without
  engineering, what to tell the customer, when to escalate and what to include.
- *Part 2 — For on-call engineers*: confirm, impact, investigate, remediate, verify,
  with literal commands.

Both are `covers`-linked to the code that implements the feature, so the next change
to that code makes them stale, and the next merge redrafts them.

## Setup

1. Add the `ANTHROPIC_API_KEY` repository secret. Without it the workflow skips
   with a notice and never fails.
2. Let Actions open pull requests: Settings, Actions, General, Workflow permissions,
   "Allow GitHub Actions to create and approve pull requests". Or add a
   `GOTDOCS_DRAFT_TOKEN` secret holding a token with contents and pull-requests write.
   Pull requests opened with the default `GITHUB_TOKEN` do not trigger other
   workflows, so the `gotdocs` check job only runs on the drafted pull request when
   `GOTDOCS_DRAFT_TOKEN` is set.
3. Optional repository variables: `GOTDOCS_DRAFT_MODEL` (a Claude model alias or
   name) and `GOTDOCS_DRAFT_MAX_USD` (spend cap per run, default `5`).

To skip a pull request, label it `gotdocs-skip` or `no-docs` before merging. To draft
for a pull request that merged earlier, run the workflow by hand (Actions, gotdocs
draft, Run workflow) with its number.

## What keeps it safe

- **The CLI stays offline.** The model runs only in the workflow. `bin/gotdocs`
  gains a document type and nothing else.
- **Nothing lands without review.** Output is a separate pull request; new pages are
  `status: draft` until a person promotes them.
- **Claude cannot run arbitrary commands.** `--allowedTools` grants file tools,
  `bin/gotdocs` and read-only `git`. No push, no commit, no network tools. Claude
  Code runs with `--bare`, so repository hooks and MCP config are not loaded.
- **Only docs reach the commit.** The guard step reverts or deletes every change
  outside the configured roots, including `.gotdocs/config.json` and the
  templates, whatever the model did, then regenerates the index itself.
- **No loops.** Pull requests from `gotdocs/drafts/` branches never trigger a draft.
- **Unknowns are visible.** The skill forbids inventing flags, dashboards, channels
  or limits; it writes `TODO(confirm): <question>` instead, and the pull request body
  lists every one.
- **Cost is capped** per run by `--max-budget-usd` and `--max-turns 80`.

## Running it by hand

The skill also works interactively: in Claude Code, say "draft docs for PR 123" or
run `/gotdocs-draft`. It gathers the same inputs with `gh api` and leaves the changes
uncommitted for you to review.

## Related

- [agent-workflow.md](agent-workflow.md) — all five skills
- [enforcement.md](enforcement.md) — the check and record jobs this sits beside
- [doc-format.md](doc-format.md) — frontmatter, including `type: feature`
