---
id: replace-me-runbook-id
title: "Runbook: Replace Me — Observable Symptom"
type: runbook
summary: "What is broken, as the customer or the alert describes it, and what this runbook resolves. Name the symptom, not the internal cause. Max 200 chars."
covers:
  - path/to/code/**
owners: ["@your-handle"]
tags: [runbook, replace-me]
status: draft
updated: 2026-08-14
verified_at: 0000000
---

# Runbook: Replace Me — Observable Symptom

<!--
  Delete this comment block when you fill the template in.
  This runbook has two halves for two readers.
  - Part 1 is for support: plain language, no shell access assumed, things they can check
    in the product or admin tools, what to tell the customer, and when to hand off.
  - Part 2 is for the on-call engineer, possibly at 3am, possibly an agent: literal
    copy-pasteable commands, what good and bad output look like.
  Rules:
  - Title it by the SYMPTOM (what the customer reports or the pager says), not the cause.
  - One runbook per symptom. If you are writing "or, if instead...", split the file.
  - Mark anything destructive or irreversible in bold, with the blast radius.
  - Unknowns are marked "TODO(confirm):" with the question, never guessed.
-->

## Part 1 — For support

### What the customer reports

How the problem looks from outside, in the customer's words. Quote on-screen text and error
messages exactly.

- "The customer says ..."
- On screen: `the exact message they see`

### Check first

Things support can check without engineering, in order. Stop at the first one that explains it.

1. **Is this expected behavior?** Compare with Limits in `features/replace-me.md`.
   If it matches a documented limit, it is not a bug: use the reply below.
2. **Is the feature available to this customer?** Plan, role, setting or rollout.
3. **Is it one customer or many?** Check the status page and recent tickets for the same
   message.

### What to tell the customer

- If it is expected behavior: a short, plain explanation and any workaround.
- If it is a problem we are fixing: what to say while engineering looks, without promising
  a time.

### When to escalate to engineering

Escalate when any of these are true:

- More than one customer reports it, or one customer cannot work at all
- Data looks wrong, missing or visible to the wrong person
- The checks above do not explain it

Include in the escalation: the customer or account id, the exact message, when it started,
and which checks above you ran with their results.

- Escalation channel: `#your-channel`
- Owning team: `@your-team`

## Part 2 — For on-call engineers

### Confirm it is this

Fast checks that distinguish this problem from things that look like it.

```sh
# 1. the one command that proves it
replace-me --check
```

- **It is this if:** the specific output you see.
- **It is NOT this if:** the output that means you are in a different runbook — say which one.

### Impact

- User-visible effect:
- Data loss / correctness risk: yes / no — explain
- Severity guidance: when to escalate immediately vs. handle in hours
- Does it self-heal? If yes, in how long

### Investigate

Ordered checks. Stop as soon as one identifies the cause and jump to the matching remediation.
Each step: the command, what good looks like, what bad looks like.

1. **Recent deploy or config change?**
   ```sh
   git log --oneline -10 -- path/to/code
   ```
   Good: nothing in the incident window. Bad: a change landed just before onset → Roll back.

2. **Feature flag or setting changed?**
   ```sh
   replace-me flags get replace-me-flag
   ```
   Bad: flipped in the incident window → Turn the feature off.

3. **Dependency healthy?**
   ```sh
   replace-me ping-dependency
   ```
   Bad: timeouts → this is the dependency's incident; see `dependencies/replace-me.md`.

### Remediate

One subsection per cause found above. Fastest safe mitigation first.

#### Turn the feature off
```sh
replace-me flags set replace-me-flag off
```
Expected effect, and what customers see while it is off.

#### Roll back
```sh
replace-me deploy --to <previous-sha>
```
**Destructive/irreversible?** State it here with the blast radius.

### Verify resolved

```sh
replace-me --check
```

- The symptom is gone and stays gone for N minutes.
- No new errors matching the message above.
- Tell support so they can reply to waiting customers.
- File a follow-up if you applied a temporary mitigation.

### Related

- `features/replace-me.md` — what the feature does and its documented limits
- `docs/replace-me.md` — how the component actually works
- `runbooks/replace-me-adjacent.md` — the runbook this is easily confused with
