# Architecture

## High-Level Design

Castor is an embedded task system with three main roles:

1. **Application/Producer**: defines tasks and submits them.
2. **BeaverDB file**: durable local coordination/state.
3. **Worker**: executes ready tasks in thread/process pools.

## Components

### Manager (`castor/core.py`)

The `Manager` owns:

- BeaverDB connection.
- Task registry (callables by task name).
- Task state dict (`castor_tasks`).
- Pending/scheduled queues.
- Cancellation flags dict.
- Live channel (`castor_logs`) and persistent event log (`castor_events`).

It provides:

- Task binding/registration.
- Submission and scheduling.
- Task lookup/listing/stats.
- Stale report (read-only).
- Recent events.
- Prune/cleanup.
- DB close/context manager.

### Task Proxy and Handle (`castor/core.py`)

- `TaskProxy`: unbound task blueprint created by `@task`.
- `_BoundTask`: task bound to a manager.
- `TaskHandle`: user-facing handle for status/join/resolve/cancel.

### Server (`castor/server.py`)

The server loop:

1. Peeks scheduled tasks and dispatches those due.
2. Waits for pending tasks with timeout.
3. Dispatches tasks to thread or process executor.
4. Runs task lifecycle: mark running, execute, succeed/fail/cancel, push result, handle repetition.

Process tasks use `ProcessPoolExecutor` with `spawn`. The worker entrypoint reimports the manager from `module:variable` so subprocesses have a fresh manager/DB connection.

### CLI (`castor/cli.py`)

Typer-based CLI for worker execution and inspection. It closes manager DB in `finally`.

### Dashboard (`castor/ui.py`)

Rich TUI that displays pending count and live log messages from `castor_logs`.

## Data Layout

| Collection | Type | Purpose |
|---|---|---|
| `castor_tasks` | dict | Task records by ID |
| `castor_pending_tasks` | queue | Ready task IDs |
| `castor_scheduled_tasks` | queue | Scheduled task IDs (priority by timestamp) |
| `results::{task_id}` | queue | Per-task result payload |
| `castor_cancellation_flags` | dict | Cooperative cancellation flags |
| `castor_logs` | channel | Live logs/events |
| `castor_events` | log | Persistent event history |

## Task Lifecycle

```text
pending -> running -> success
                 -> failed
                 -> cancelling
```

Repetition may enqueue a new pending instance according to schedule settings.

## Best-Effort Semantics

Castor does not provide transactional exactly-once task execution. It aims for simple, observable, local-first behavior. Operators can inspect stale tasks and events, but Castor does not automatically recover or retry them.
