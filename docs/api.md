# Python API Reference

## Manager

```python
from beaver import BeaverDB
from castor import Manager

db = BeaverDB("tasks.db")
manager = Manager(db, tasks=[...])  # tasks optional
```

### Methods

- `task(mode, daemon=False, cancellable=False)`: decorator for simple mode; returns a bound task proxy.
- `bind(tasks_or_modules)`: binds `TaskProxy` objects or modules containing them.
- `submit(task, at=...)`: low-level submit for a `Task` object.
- `get_task(task_id) -> Task | None`: fetch task record.
- `list_tasks(status=None) -> list[Task]`: list tasks, optionally filtered by status.
- `stale_tasks(older_than_seconds=300) -> list[Task]`: report stale running/pending tasks. Read-only.
- `recent_events(limit=50, task_id=None) -> list[LogMessage]`: recent persistent events.
- `stats() -> dict[str, int]`: counts by status plus `total`.
- `prune(older_than_seconds=None) -> int`: remove terminal tasks and clean result queues/cancellation flags.
- `close()`: close underlying BeaverDB.

## Task Decorators

### Bound/simple mode

```python
@manager.task(mode="thread")
def my_task(x):
    return x
```

### Decoupled mode

```python
from castor import task

@task(mode="process")
def my_task(x):
    return x
```

Both return a task proxy with `.submit(...)`.

## Submit Arguments

```python
handle = my_task.submit(*args, at=None, delay=None, every=None, times=None, until=None, **kwargs)
```

- `at`: datetime for scheduled execution.
- `delay`: seconds or timedelta before execution.
- `every`: repeat interval in seconds or timedelta.
- `times`: max repetitions (requires `every`).
- `until`: datetime limit for repetition (requires `every`).

## TaskHandle

Returned by `.submit(...)`.

- `id: str`
- `status() -> TaskStatus`
- `join(timeout=None) -> Any`
- `resolve(timeout=None) -> Any` (async)
- `cancel() -> None`

`join()`/`resolve()` raise `TimeoutError` on timeout and `Exception` when task status is `failed` or `cancelling`.

## Models

### Task

Key fields:

- `id`, `task_name`, `status`, `mode`, `daemon`, `cancellable`
- `args`, `kwargs`
- `enqueued_at`, `started_at`, `finished_at`
- `result`, `error`, `error_type`, `traceback`
- `execute_at`, `execute_every`, `execute_times`, `execute_until`

### TaskResult

- `id`, `status`, `error`, `error_type`, `traceback`, `result`

### LogMessage

- `id`, `task`, `message`, `level` (`info` or `error`)
