# Think Spec

[中文](README.md) | [English](README.en.md)

A Spec-Driven Development skill set. It combines Kiro's three-phase flow (requirements → design → tasks) with OpenSpec's spec structure (main specs / change deltas / archive), and integrates with think-tpad and doc-share through MCP.

> Principle: **Think it through before writing code. The spec is the truth; code is its implementation.**

## Table of Contents

- [Features](#features)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Responsibilities of the Three Systems](#responsibilities-of-the-three-systems)
- [Quick Start](#quick-start)
- [Detailed Skill Usage](#detailed-skill-usage)
- [CLI Reference](#cli-reference)
- [Directory Layout](#directory-layout)
- [Spec Writing Cheatsheet](#spec-writing-cheatsheet)
- [Configuration](#configuration)
- [Hard Rules](#hard-rules)
- [FAQ](#faq)
- [Tests](#tests)

## Features

- Three-phase flow: requirements (EARS syntax + scenarios) → design → tasks. Each phase waits for user confirmation before the next begins.
- Main spec + delta + archive: the current truth of the system lives only in `specs/`. Changes are expressed as `ADDED / MODIFIED / REMOVED` deltas and merged on archive.
- External integration: requirements / bugs are mirrored to think-tpad with status transitions; archived main specs and change records are published to the doc-share knowledge base.
- Brownfield support: reverse-engineer main specs from existing code.
- Zero-dependency CLI: `scripts/spec_cli.py` uses only the Python standard library for validation, merging, archiving, and export.

## Prerequisites

| Dependency | Notes |
|---|---|
| Python 3 | Runs `spec_cli.py` |
| A skill-capable AI environment (e.g. CodeBuddy) | Loads skills and recognizes slash commands |
| `tpad` MCP (optional) | Connects to think-tpad for requirement / bug work items |
| `docshare` MCP (optional) | Connects to doc-share for knowledge storage and search |

Without the two MCPs, the local flow (specs, changes, validation, archive) still works fully; external pushes are listed as "pending".

## Installation

This repository is the **overview and shared resources** (skill name `think-spec`). The actual operations are performed by five command skills:

```
think-spec-init  think-spec-proposal  think-spec-apply  think-spec-archive  think-spec-status
```

Command skills reference this directory via `../think-spec/`, so they **must live in the same skills directory as `think-spec`** (user-level or project-level), for example:

```
<skills dir>/
├── think-spec/              # this directory
├── think-spec-init/
├── think-spec-proposal/
├── think-spec-apply/
├── think-spec-archive/
└── think-spec-status/
```

## Responsibilities of the Three Systems

```
AI session (CodeBuddy)
 ├─ think-spec skills ──► local .think-spec/          precise requirement truth (EARS + scenarios + deltas)
 ├─ tpad MCP          ──► think-tpad project          requirement / bug work items + status transitions
 └─ docshare MCP      ──► doc-share project KB        main specs / change records / conventions (storage & search)
```

- **Local is the truth.** The requirement description in think-tpad is a **read-only mirror**; to change a requirement you must go through `think-spec-proposal`.
- doc-share holds post-archive knowledge, used to answer "what does the knowledge base say about...".
- Tool contracts, field mappings, and transition rules: see [`references/integrations.md`](references/integrations.md).

## Quick Start

In your target project, run the slash commands in order:

```
1. @command://think-spec-init                          # one-time setup
2. @command://think-spec-proposal support email login  # requirements → design → tasks (confirm each phase)
3. @command://think-spec-apply add-email-login         # implement task by task
4. @command://think-spec-archive add-email-login       # validate, merge, archive, publish
```

Use `@command://think-spec-status` at any time to check progress. You can also speak naturally (e.g. "create a change: support email login"); the AI routes it automatically per the table below.

```
think-spec-init ──► think-spec-proposal ──► think-spec-apply ──► think-spec-archive
   (once)           req → design → tasks    implement & tick      validate → merge → archive → publish
                    create requirement/bug   transition: in dev   transition: done + knowledge base
                              think-spec-status can be run any time
```

## Detailed Skill Usage

### Command Overview

| Command | OpenSpec equivalent | What it does | External actions |
|---|---|---|---|
| `think-spec-init` | `/openspec:init` | Creates `.think-spec/`, binds think-tpad and doc-share, distills steering, reverse-engineers specs for existing projects | Find/create the KB, reuse or create the 4 global categories, publish steering |
| `think-spec-proposal` | `/openspec:proposal` | Requirements → design → tasks, waiting for confirmation after each phase | Create/update a requirement or bug, transition to "confirmed" |
| `think-spec-apply` | `/openspec:apply` | Implements `tasks.md` item by item and ticks them off | Transition to "in progress" |
| `think-spec-archive` | `/openspec:archive` | Validate → tick acceptance criteria → merge main specs → archive | Transition to "done", publish main specs and change record to the KB |
| `think-spec-status` | `/openspec:status` | Read-only view of main specs, change progress, binding completeness, pending docs | Read-only |

### Automatic Intent Routing

| What you say | Command executed |
|---|---|
| The project has no `.think-spec/` | `think-spec-init` |
| There is code but `specs/` is empty | `think-spec-init` (brownfield generation) |
| New feature / change requirement / remove feature / fix bug (behavior changes) | `think-spec-proposal`, then `think-spec-apply` after confirmation |
| "Implement / continue `<change>`" | `think-spec-apply` |
| "Finish / wrap up / archive `<change>`" | `think-spec-archive` |
| Ask about spec content, progress, or "what does the KB say" | `think-spec-status` |

> Changes with no behavior change (pure refactor, formatting, typos) do not need a change; just do them directly.

### 1. `think-spec-init` — Initialize (once per project)

**When**: the project has no `.think-spec/`, or has code but no main specs.

**Triggers**: `@command://think-spec-init`, "init spec", "bind project", "initialize specs".

**Flow**:

1. Create `.think-spec/` (`steering/`, `specs/`, `changes/archive/`, `config.yaml`).
2. Bind the think-tpad project: it asks for the project ID (from the page URL `/tpad/projects/<id>`), verifies it via `tpad_get_project`, and confirms the `tpad_states` mapping. Optionally provide `tpad_user_id` (visible in your profile) so assignee / verifier are set automatically.
3. Bind the doc-share knowledge base: look up by project name, create it if missing; ensure the 4 categories (Main Specs / Change Records / Bug Fixes / Project Conventions) exist, reusing same-name ones.
4. Distill steering (`product.md`, `tech.md`, `structure.md`) and publish it to the KB.
5. Brownfield: scan the code and reverse-engineer `specs/<capability>/spec.md` (see [`references/brownfield.md`](references/brownfield.md)).

**Output**: the `.think-spec/` directory, a filled-in `config.yaml`, and steering files.

### 2. `think-spec-proposal` — Create a change (three phases)

**When**: any change with behavior impact — new feature, changed requirement, removed feature, bug fix.

**Usage**: `@command://think-spec-proposal <one-line description>`, e.g. `@command://think-spec-proposal support email login`.

**The change-name prefix determines the type**:

| Prefix | Meaning | think-tpad work item | doc-share category |
|---|---|---|---|
| `add-*` | New feature | requirement | Change Records |
| `change-*` | Change requirement | update the original requirement | Change Records |
| `remove-*` | Remove feature | original requirement → "cancelled / closed" | Change Records |
| `fix-*` | Bug fix | bug | Bug Fixes |

Change names may only contain lowercase letters, digits, `-`, `_`, and must start with a letter or digit.

**Three phases** (the AI stops after each phase for your confirmation; ask for edits before continuing):

| Phase | Output files | Content | External actions |
|---|---|---|---|
| 1. Requirements | `proposal.md` + delta `specs/<capability>/spec.md` | Why, EARS requirements, scenarios, acceptance criteria | After confirmation, create/update the requirement or bug and transition to "confirmed" |
| 2. Design | `design.md` | Approach, interface changes, risks | Append a design summary as a comment |
| 3. Tasks | `tasks.md` | Task list; each task references requirements via `- **Requirements**: name1, name2` | Append a task summary as a comment |

**Notes**:

- The AI writes no implementation code before you confirm.
- If the change already has a think-tpad work item, it first detects whether the mirror was edited in the UI and stops to show you the diff if so.
- Afterwards, run `validate` to check delta format and task references.

### 3. `think-spec-apply` — Implement

**When**: after all three proposal phases are confirmed.

**Usage**: `@command://think-spec-apply <change>`, or say "continue implementing `<change>`".

**Flow**:

1. Read `proposal.md`, `design.md`, `tasks.md`, and steering.
2. Fill in the think-tpad assignee / verifier and transition to "in progress" (only following `transitions[]`).
3. Implement `tasks.md` item by item, ticking each one (`- [x]`) as it completes.
4. Self-check against the requirement scenarios.

**Output**: code plus a fully ticked `tasks.md`. You can interrupt at any time; the next `apply` resumes from the first unticked task.

### 4. `think-spec-archive` — Wrap up and archive

**When**: all tasks are done and verified.

**Usage**: `@command://think-spec-archive <change>`, or say "finish / archive `<change>`".

**Flow**:

1. `validate` the deltas and task references.
2. Tick the acceptance criteria in `proposal.md`.
3. `sync`: merge deltas into the main specs (`ADDED` appends, `MODIFIED` replaces the whole block, `REMOVED` deletes).
4. `archive`: move to `changes/archive/<date>-<change>/`. Refused if tasks are incomplete (requires `--force`).
5. Transition the think-tpad work item to "done" (bugs to "resolved"; "verified / closed" is left to a human).
6. Publish to doc-share: update affected main-spec docs, create the change-record doc, and write IDs back to `links`.

**Note**: a failed push does not block the local archive; missing docs are listed as "pending" by `status` / `pending`.

**Concurrency guard**: `new` records the hash of every requirement block in the main specs to `changes/<change>/.basis.json`. If another archive has since changed one of those requirements, `validate` / `archive` reports "baseline drift" and refuses to merge (previously it silently overwrote). Update the delta against the latest main spec and retry, or pass `--force` after confirming.

**Stale-doc detection**: `link` records a hash of the content (`doc_hash`) when writing a doc ID. If the main spec / steering file changes afterwards, `status` / `pending` lists it as stale (`mode=update`). After `docshare_update_doc`, run `link` again with the same ID to refresh the hash, otherwise it keeps showing as stale.

### 5. `think-spec-status` — Read-only view

**When**: you want progress, spec content, binding completeness, or to query the KB.

**Usage**: `@command://think-spec-status`, or ask "what changes exist / how is progress / what does the KB say".

**Shows**: capabilities and requirement counts of main specs, task progress and validation results of in-flight changes, think-tpad / doc-share binding completeness, work item / doc IDs per change, and pending docs. When answering "what does the KB say", it first runs `docshare_search_docs` (with `project_id`) and then reads the full document.

### Typical Scenarios

**A. New project / first use**

```
@command://think-spec-init
```

**B. Add a feature**

```
@command://think-spec-proposal support email login   # confirm requirements → design → tasks
@command://think-spec-apply add-email-login
@command://think-spec-archive add-email-login
```

**C. Fix a bug**

```
@command://think-spec-proposal fix: session expires right after login   # change name will start with fix-
@command://think-spec-apply fix-session-expire
@command://think-spec-archive fix-session-expire
```

**D. Change / remove an existing requirement**: use `change-*` / `remove-*`. MODIFIED must rewrite the entire requirement; REMOVED must include `**Reason**` and `**Migration**`.

**E. Re-push to the KB**: after an external push fails, `pending --json` lists missing (`mode=create`) and stale (`mode=update`) items; the AI calls `docshare_create_doc` / `docshare_update_doc` and writes the ID back with `link`.

## CLI Reference

```bash
python -X utf8 <skill_dir>/scripts/spec_cli.py <cmd>
```

`<skill_dir>` is the directory containing `SKILL.md`; `-X utf8` avoids garbled output on Windows GBK consoles. Run commands from the target project directory.

| Command | Description |
|---|---|
| `init` | Create `.think-spec/` in the current directory (refuses nesting if a parent already has one) |
| `new <change>` | Create a change from templates (`proposal.md` / `design.md` / `tasks.md`) and record the main-spec baseline hashes |
| `list` | List main specs and in-flight changes |
| `status [change]` | Task progress and validation results; with no argument, also lists pending / stale docs and unfinished external operations |
| `validate <change>` | Validate delta format, requirement names, and task references; reports "baseline drift" if the main spec changed after the change was created |
| `sync <change> [--force]` | Merge deltas into the main specs |
| `archive <change> [--force]` | Merge and archive; incomplete tasks require `--force` |
| `check [capability]` | Check the main spec's own format |
| `export <change> [--with-specs]` | Export the change record (for publishing to the KB); after archive it only lists the affected main specs and their doc IDs — pass `--with-specs` to embed the full main specs |
| `export-spec <capability>` | Export a main spec (for publishing to the KB) |
| `pending [--json]` | List docs to push (no doc ID yet, `mode=create`) and docs to refresh (local content changed, `mode=update`) |
| `link <links-path> <id> [--field doc\|work_item\|version]` | Write an external object ID back to `config.yaml`, preserving comments and line endings; records a content hash for `doc` |
| `plan <change> [--action work-item\|doc\|all]` / `plan --spec <cap>` | Generate external-operation parameters (idempotency key, search query, mirror description skeleton, title / content); `--mark` registers an unfinished operation, `--clear` removes it |

## Directory Layout

This repository:

```
think-spec/
├── SKILL.md              # skill entry: overview, workflow decisions, hard rules
├── README.md / README.en.md
├── scripts/spec_cli.py   # CLI
├── references/           # spec-format / steering / brownfield / integrations
├── assets/               # templates used by init / new (steering, change, config.yaml)
└── tests/test_cli.py
```

`.think-spec/` in the target project:

```
.think-spec/
├── config.yaml          # flow switches + project bindings + links (change ↔ work item ↔ doc)
├── steering/            # long-lived project conventions (always read)
│   ├── product.md       #   who it's for, what it solves, what it won't do
│   ├── tech.md          #   tech stack, coding / testing conventions
│   └── structure.md     #   directory organization, where new code goes
├── specs/               # main specs: what the system "actually does" today
│   └── <capability>/spec.md
└── changes/             # in-flight changes
    ├── <change-name>/
    │   ├── proposal.md  #   why + requirements (EARS) + acceptance criteria
    │   ├── design.md    #   approach, interface changes, risks
    │   ├── tasks.md     #   task list, each referencing requirement names
    │   └── specs/<capability>/spec.md   # delta: ADDED / MODIFIED / REMOVED
    └── archive/         # completed changes, archived by date
```

## Spec Writing Cheatsheet

**EARS syntax** (one statement per requirement, no implementation details, verifiable). The spec files themselves may be written in your project's language:

```
When <trigger>, the system shall <behavior>.
The system shall <always-true behavior>.
In <state>, if <condition>, the system shall <behavior>.
```

**Scenarios**: every requirement needs at least one happy path; add error paths where there are branches.

```markdown
#### Scenario: Wrong password
- **WHEN** the user enters a wrong password
- **THEN** show "Incorrect email or password" without revealing which one is wrong
```

**Delta markers**:

| Marker | When to use | Validation |
|---|---|---|
| `## ADDED Requirements` | New requirement not in the main spec | Name must not duplicate one in the main spec |
| `## MODIFIED Requirements` | Change an existing requirement | **Rewrite the entire block**; name must already exist |
| `## REMOVED Requirements` | Delete a requirement | Name must already exist; include `**Reason**` and `**Migration**` |

Requirement names are unique within a capability and must not be renamed (rename = REMOVED + ADDED). Full examples: [`references/spec-format.md`](references/spec-format.md).

## Configuration

Key fields in `.think-spec/config.yaml`:

| Field | Description |
|---|---|
| `project.name` | Project name, same as the think-tpad project name |
| `project.tpad_project_id` | think-tpad project ID |
| `project.tpad_states` | Semantic key → actual state name, e.g. `{confirmed: ready, in_progress: in_progress, done: done}` |
| `project.tpad_user_id` | ID of the key's owner (optional); used to auto-set assignee / verifier |
| `project.docshare_project_id` | doc-share knowledge base ID |
| `project.docshare_categories` | IDs of the four categories: `spec` / `change` / `bug` / `steering` |
| `links` | Mapping of changes / main specs / steering ↔ work item / doc IDs. **Maintained automatically; do not edit by hand** (use the `link` command) |
| `confirm_between_phases` | Whether to wait for confirmation between phases (default `true`) |
| `require_task_refs` | Whether each task must reference a requirement (default `true`) |
| `require_all_tasks_done` | Whether all tasks must be done before archiving (default `true`) |
| `tpad_requirement_readonly` | Whether the think-tpad requirement description is a read-only mirror (default `true`) |

## Hard Rules

- Never write "should be" content directly into main specs; main specs change only through `sync`.
- Never skip phase confirmation; never write implementation code before the user confirms.
- `MODIFIED` must rewrite the whole requirement, not just the diff.
- Requirement names are unique within a capability; removing a requirement requires `Reason` and `Migration`.
- Before any external write, check `links`: update if an ID exists, create only otherwise, then write the ID back.
- Before a status transition, call `tpad_get_work_item` and follow only the returned `transitions[]`; never override human-set suspended / cancelled / closed states.
- A failed external push does not block the local flow; it is listed as pending by `status` / `pending`.

## FAQ

**Q: A command skill can't find `think-spec`?**
Make sure all of them are in the same skills directory; command skills reference it via `../think-spec/`.

**Q: Can I use it without think-tpad / doc-share?**
Yes. Without bindings the local flow is fully usable. Leave the `project` section empty; external actions are skipped or listed as pending.

**Q: A transition fails with `TRANSITION_ACTOR_MISMATCH`?**
The actor (the key's owner) must be the work item's assignee or verifier. Set `project.tpad_user_id`, or let the AI fill `assigneeId` / `verifierId` via `tpad_update_work_item`. Use `overrideActor` only with your explicit consent.

**Q: What if I edit the requirement description in think-tpad?**
The description is a read-only mirror. The next proposal detects the missing mirror marker and stops to show you the diff. Change requirements through `think-spec-proposal`.

**Q: Archive says "an archived change with the same name already exists"?**
Change names must be unique across the archive; rename it (e.g. `add-email-login-2`).

**Q: Garbled CLI output on Windows?**
Run with `python -X utf8 ...`.

## Tests

```bash
python -X utf8 -m unittest discover -s tests -v
```
