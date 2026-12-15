# Castor Design

## Overview

Castor is a minimalistic, embedded background task library for Python. It uses [BeaverDB](https://github.com/syalia-srl/beaver) (SQLite-backed, local-first) as its persistence and coordination layer.

Castor is designed for applications where a full distributed broker (Redis, RabbitMQ, etc.) is unnecessary. It provides explicit task execution modes, a simple API, and best-effort semantics.

## Goals

- **Embedded and local-first:** one SQLite database file, no external services.
- **Explicit configuration:** no global state; `Manager` owns configuration.
- **Simple developer experience:** decorate, submit, join/resolve.
- **Decoupled workers:** producers and workers communicate through the database.
- **Clear concurrency model:** `thread` for I/O-bound tasks, `process` for CPU-bound tasks.
- **Operational visibility:** live channel logs, persistent event log, CLI inspection.

## Non-Goals (Current Best-Effort Release)

- Exactly-once or at-least-once delivery guarantees.
- Automatic retries, backoff, or dead-letter queues.
- Lease/heartbeat recovery with automatic requeue.
- Distributed multi-host broker semantics beyond what SQLite/BeaverDB can provide.

## Architecture

### Components

1. **Manager (`castor/core.py`)**
   - Owns the BeaverDB connection and task registry.
   - Binds task definitions.
   - Creates task records and enqueues them.
   - Provides inspection APIs: `get_task`, `list_tasks`, `stale_tasks`, `recent_events`, `stats`, `prune`.
   - Publishes live log messages to a BeaverDB channel and persists events to a BeaverDB log.

2. **Task Proxy / Handle (`castor/core.py`)**
   - `@manager.task(...)` and `@task(...)` create task proxies.
   - `.submit(...)` enqueues a task and returns a `TaskHandle`.
   - `TaskHandle.join()` blocks synchronously; `TaskHandle.resolve()` awaits asynchronously.
   - `TaskHandle.cancel()` requests cooperative cancellation.

3. **Server (`castor/server.py`)**
   - Polls scheduled and pending BeaverDB queues.
   - Dispatches thread tasks to `ThreadPoolExecutor`.
   - Dispatches process tasks to `ProcessPoolExecutor` with `spawn` context (required by Beaver 2.x reactor thread).
   - Updates task state, writes results, handles repetition, and emits events.

4. **CLI (`castor/cli.py`)**
   - `run`: starts worker.
   - `tasks/task`: inspect tasks.
   - `stale`: report stale running/pending tasks (report only).
   - `events`: show persistent event log.
   - `prune`: remove terminal tasks and clean result queues/cancellation flags.
   - `stats`: task counts by status.

5. **Dashboard (`castor/ui.py`)**
   - Optional Rich TUI for live logs and pending count.

## BeaverDB Data Model

Castor stores state in BeaverDB collections:

- **`castor_tasks` (dict, model=`Task`)**: task state by task ID.
- **`castor_pending_tasks` (queue)**: ready task IDs.
- **`castor_scheduled_tasks` (queue)**: scheduled task IDs, priority by timestamp.
- **`results::{task_id}` (queue, model=`TaskResult`)**: per-task result payload.
- **`castor_cancellation_flags` (dict)**: cooperative cancellation flags.
- **`castor_logs` (channel, model=`LogMessage`)**: live log/events for UI.
- **`castor_events` (log, model=`LogMessage`)**: persistent event history.

## Task Model

Key fields in `Task`:

- Identity/execution: `id`, `task_name`, `mode`, `daemon`, `cancellable`, `args`, `kwargs`.
- State: `status` (`pending`, `running`, `success`, `failed`, `cancelling`).
- Timing: `enqueued_at`, `started_at`, `finished_at`, `execute_at`.
- Repetition: `execute_every`, `execute_times`, `execute_until`.
- Result/error: `result`, `error`, `error_type`, `traceback`.

`TaskResult` carries terminal result payloads through `results::{task_id}`.

## Execution Flow

1. Producer calls `task.submit(...)`.
2. Manager creates a `Task` record in `castor_tasks`.
3. Manager enqueues task ID in `castor_scheduled_tasks` or `castor_pending_tasks`.
4. Worker server polls queues and dispatches by mode.
5. Task execution updates status/result/error.
6. Result is pushed to `results::{task_id}`.
7. `TaskHandle.join()/resolve()` reads the result queue.

## Cancellation

Cancellation is cooperative:

- Task must be defined with `cancellable=True`.
- Cancellable task should be a generator and `yield` at safe checkpoints.
- `handle.cancel()` sets a cancellation flag.
- Worker checks the flag before checkpoints and marks task as `cancelling`.

## Best-Effort Guarantees

- Tasks may be lost or left stale if a worker crashes at an unlucky point.
- No automatic retry/requeue is performed.
- `stale` CLI command reports stale tasks; it does not mutate them.
- Applications should make side-effecting tasks idempotent when possible.

## Beaver 2.x Notes

Castor targets `beaver-db>=2.5,<3` and Python `>=3.12`.

Beaver 2.x uses an async core with a sync portal and a background reactor thread. Because of that:

- Process workers must use `spawn`, not `fork`.
- DB handles should be closed cleanly by CLI/server shutdown paths.
- Persistent event logs and channel logs are both used for observability.
