---
name: kanban
description: Orchestrate and work within Hermes Kanban multi-agent board — create tasks, route work, complete, block, and recover stuck workers.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [kanban, multi-agent, orchestration, workflow, routing]
    related_skills: [hermes-agent, autonomous-ai-agents]
---

# Kanban — Multi-Agent Task Board

Hermes Kanban enables multi-agent collaboration through a durable task board. Profiles (independent Hermes instances) claim tasks, produce output, and hand off to the next profile in the pipeline — all with persistent state, dependency tracking, and human-in-the-loop support.

## When to Use

- You need multiple specialists (research, implement, review) collaborating on one workflow
- Work should survive agent crashes or restarts
- The user wants to interject mid-workflow
- Multiple subtasks can run in parallel for speed
- The audit trail matters for reproducibility

## Architecture

```yaml
Roles:
  Orchestrator profile: Decomposes goals → creates kanban cards with dependencies → routes to specialists. Never executes work itself.
  Worker profile: Claims ready cards → executes work → completes or blocks for review. Has file/terminal/code access.
  Dispatcher (engine): Manages task lifecycle. Promotes `todo` → `ready` when dependencies are met. Spawns worker processes. Handles retries.
```

## Subsections

### 1. Orchestrator — Decomposition Playbook

Load `references/kanban-orchestrator.md` when playing the orchestrator role. Key rules:

- **Discover profiles before planning.** The dispatcher silently drops unknown assignees. Run `hermes profile list` or ask the user.
- **Decompose, don't execute.** Extract independent workstreams into separate cards. Use `kanban_create(title=..., assignee=..., parents=[...])` to express dependencies.
- **Show the task graph** to the user before creating cards.
- **Fan-out + fan-in:** N parallel research cards, one synthesis card with them as parents.

### 2. Worker — Pitfalls and Examples

Load `references/kanban-worker.md` when executing a claimed card. Key rules:

- **Always `kanban_show` first** — task may have been blocked or reassigned since dispatch.
- **Use `kanban_block(reason=...)`** for decisions, not `clarify()` — there's no live user.
- Good handoff metadata (`changed_files`, `tests_passed`, `decisions`) makes downstream workers more effective.
- **Heartbeats** name progress (epochs, rows scanned), not "still working."

### 3. Stuck Workers

When a worker crashes repeatedly (OOM, wrong model, bad credential):
- **Reclaim** (`hermes kanban reclaim <id>`) — abort and reset to ready.
- **Reassign** (`hermes kanban reassign <id> <profile> --reclaim`) — switch to a different profile.
- **Change model** in the profile's config.yaml, then reclaim.

### 4. Goal-Mode Cards (Persistent Workers)

For open-ended tasks that need multiple turns, pass `goal_mode=True` in `kanban_create`. The worker keeps running with full context retained; a judge evaluates progress against the card's acceptance criteria after each turn.

## Pitfalls

- **Inventing profile names** — the dispatcher silently ignores unknown assignees. `kanban_list(assignee="name")` returns empty, not an error.
- **Over-linking** — "finally check X" may be parallel if X is static config/docs. Link only true data dependencies.
- **Using `delegate_task` for cross-agent work** — `delegate_task` is for short reasoning subtasks inside ONE run. `kanban_create` is for durable cross-agent handoffs.
- **Tenant leakage** — pass `tenant=os.environ.get("HERMES_TENANT")` on creates when running in a namespaced environment.
- **Argument order in `kanban_link`** — `parent_id` first, `child_id` second.

