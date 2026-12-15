# Tasks and Workers

## Defining Tasks

Castor supports two task-definition styles.

### Simple mode: `@manager.task`

Use this when the manager and tasks live in the same module.

```python
from beaver import BeaverDB
from castor import Manager

db = BeaverDB("tasks.db")
manager = Manager(db)


@manager.task(mode="thread")
def send_email(recipient: str):
    return {"recipient": recipient, "status": "sent"}
```

### Decoupled mode: `@task`

Use this when task definitions should be separate from manager configuration.

```python
# tasks.py
from castor import task


@task(mode="process")
def generate_report(month: str):
    return {"month": month}
```

```python
# main.py
from beaver import BeaverDB
from castor import Manager
import tasks

db = BeaverDB("tasks.db")
manager = Manager(db, tasks=[tasks])
```

## Execution Modes

Every task must declare a mode:

- `mode="thread"`: for I/O-bound tasks (network, disk, external APIs).
- `mode="process"`: for CPU-bound tasks.

Castor runs process tasks with `ProcessPoolExecutor(..., mp_context=multiprocessing.get_context("spawn"))` for compatibility with BeaverDB 2.x.

## Submitting Tasks

Call `.submit(...)` to enqueue a task. It returns a `TaskHandle`.

```python
handle = send_email.submit("alice@example.com")
print(handle.id)
print(handle.status())
print(handle.join(timeout=10))
```

## TaskHandle

`TaskHandle` provides:

- `id`: task identifier.
- `status()`: current task status.
- `join(timeout=None)`: blocks until completion and returns result. Raises on failure/cancellation.
- `resolve(timeout=None)`: async equivalent of `join()`.
- `cancel()`: requests cooperative cancellation.

## Task Statuses

Castor task statuses are:

- `pending`
- `running`
- `success`
- `failed`
- `cancelling`

Terminal statuses are `success`, `failed`, and `cancelling`.

## Results and Errors

Successful tasks return their Python result through the result queue.

Failed tasks store structured error information:

- `error`: short error message.
- `error_type`: exception/class name.
- `traceback`: full traceback when available.

`join()` and `resolve()` raise an exception when the task status is `failed` or `cancelling`.

## Best-Effort Notes

- A worker crash can leave tasks stale or lost depending on timing.
- Castor does not automatically retry failed tasks.
- `TaskHandle.cancel()` is cooperative; tasks must yield checkpoints to be cancellable.
