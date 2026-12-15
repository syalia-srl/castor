# Castor

<!-- Project badges -->
![PyPI - Version](https://img.shields.io/pypi/v/castor-io)
![PyPi - Python Version](https://img.shields.io/pypi/pyversions/castor-io)
![CI](https://github.com/syalia-srl/castor/actions/workflows/ci.yml/badge.svg)
![Github - Open Issues](https://img.shields.io/github/issues-raw/syalia-srl/castor)
![PyPi - Downloads (Monthly)](https://img.shields.io/pypi/dm/castor-io)
![Github - Commits](https://img.shields.io/github/commit-activity/m/syalia-srl/castor)

Castor is a minimalistic, embedded task manager built on [BeaverDB](https://github.com/syalia-srl/beaver). It's designed to run background tasks (both process and thread-based) in applications where a complicated, distributed broker like Redis is overkill.

It embraces the minimalistic philosophy of BeaverDB while still being feature-full for the use cases where it makes sense.

## Documentation

Full documentation is in [`docs/`](docs/index.md):

- [Getting Started](docs/getting-started.md)
- [Tasks and Workers](docs/tasks.md)
- [Scheduling and Repetition](docs/scheduling.md)
- [Cancellation](docs/cancellation.md)
- [CLI Reference](docs/cli.md)
- [Python API Reference](docs/api.md)
- [Observability and Inspection](docs/observability.md)
- [Architecture](docs/architecture.md)
- [Beaver 2.x Migration](docs/migration-beaver2.md)
- [Troubleshooting](docs/troubleshooting.md)

## Core Philosophy

- **Explicit Over Implicit:** The library avoids global state. Configuration is handled through explicit `Manager` objects, making applications more robust and testable.
- **Single Responsibility:** `castor` is a task queueing and execution library. Nothing else, nothing more.
- **Developer Experience:** The API is designed to be intuitive, requiring minimal boilerplate to turn a function into a background task.
- **Decoupled Architecture:** The application that enqueues a task is fully separate from the worker process that executes it. They communicate only through the shared database file.
- **Targeted Concurrency:** Provides clear, mandatory choices for both I/O-bound (thread) and CPU-bound (process) concurrency models on a per-task basis.
- **Best-Effort Semantics:** Castor prioritizes simplicity and local-first operation. Task execution is best-effort: there are no automatic retries, lease recovery, or exactly-once guarantees.

## Installation

```bash
pip install castor-io
```

> **Beaver 2.x migration (best-effort):** Castor now targets `beaver-db>=2.5,<3` and Python `>=3.12`. Before upgrading an existing deployment, back up your Castor `.db` file. This migration preserves Castor's best-effort semantics: no automatic retries, no lease/ack recovery, and worker crashes in critical windows may leave tasks lost or stale.

## Quickstart

Castor's API is designed to scale with your project's complexity. You can start with a simple, self-contained script and later refactor to a more robust, decoupled architecture without changing your task logic.

### Mode 1: Simple (For Scripts and Prototypes)

This is the fastest way to get started. It's perfect for single-file applications, prototypes, or simple scripts where everything is in one place.

#### 1. Create your script

In this mode, you create a Manager instance and use its @manager.task decorator to define and immediately bind your tasks.

```python
# my_script.py
import time
from beaver import BeaverDB
from castor import Manager

# 1. Setup the manager
db = BeaverDB("tasks.db")
manager = Manager(db)

# 2. Define a background task directly on the manager instance
@manager.task(mode='thread')
def send_email(recipient: str):
    """Simulates a background I/O task."""
    print(f"-> Sending email to {recipient}...")
    time.sleep(2)
    print(f"<- Email sent to {recipient}.")
    return {"recipient": recipient, "status": "sent"}

# 3. Dispatch the task and wait for the result
if __name__ == "__main__":
    print("--- Dispatching background task ---")
    email_task = send_email.submit("alice@example.com")
    print(f"Dispatched email task with ID: {email_task.id}")

    print("\n--- Waiting for result ---")
    result = email_task.join(timeout=5)
    print(f"Result from email task: {result}")
```

#### 2. Run the worker & your script

You'll need two separate terminal windows.

In Terminal 1, run the worker: The worker needs the import path to your manager instance.

```bash
castor run my_script:manager
```

In Terminal 2, run your script:

```bash
python my_script.py
```

You will see the task being dispatched in your script and processed in the worker's log.

### Mode 2: Decoupled (For Applications)

As your application grows, you'll want to separate your business logic (tasks) from your application's infrastructure (the manager). This mode is designed for maintainability, testability, and reusability.

#### 1. Define your tasks in their own module

Use the global @task decorator. This creates unbound "blueprints" of your tasks that are not tied to any specific database or manager.

```python
# tasks.py
import time
from castor import task

@task(mode='thread')
def send_email(recipient: str):
    """An I/O-bound task."""
    print(f"-> Sending email to {recipient}...")
    time.sleep(2)
    return {"status": "sent"}

@task(mode='process')
def generate_report(month: str):
    """A CPU-bound task."""
    print(f"-> Generating report for {month}...")
    time.sleep(3)
    return {"report_size_mb": 50}
```

#### 2. Create and configure the manager in your main application file

The Manager discovers and binds the tasks from your tasks module, making them live.

```python
# main.py
from beaver import BeaverDB
from castor import Manager
import tasks # Import the module containing your task blueprints

# Setup the database and manager
db = BeaverDB("prod_tasks.db")
# The manager discovers and binds the tasks from the `tasks` module.
manager = Manager(db, tasks=[tasks])

# This manager instance would typically be passed to your web framework
# or other parts of your application.
```

#### 3. Dispatch tasks from a web framework like FastAPI

Now you can import your tasks directly and they will be correctly routed through the manager you configured.

```python
# api.py
from fastapi import FastAPI
from tasks import send_email

# The manager from main.py has already configured the tasks.
app = FastAPI()

@app.post("/signup")
def handle_new_user_signup(email_address: str):
    print(f"Received signup for {email_address}, dispatching welcome email.")
    # This call is automatically routed through the configured manager
    task = send_email.submit(email_address)
    return {"message": "Welcome email is being sent!", "task_id": task.id}
```

#### 4. Run the worker & your application

In Terminal 1, run the worker: Point it to the configured manager in your main file.

```bash
castor run main:manager -i # Using interactive mode for a nice dashboard
```

In Terminal 2, run your FastAPI application:

```bash
fastapi run api:app
```

You can now send requests to your API (e.g., `curl -X POST "/signup?email_address=test@example.com"`) and see the tasks being processed by the worker.

## Features

- **Dual-Mode API**: Use the simple `@manager.task` decorator for one-off scripts or the decoupled `@task` decorator for modular, scalable applications.
- **Execution Modes:** Explicitly define tasks as `thread` (for I/O-bound work) or `process` (for CPU-bound work).
- **Task Handle:** Calling `.submit()` on a task returns a `TaskHandle` object, allowing you to check the `.status()` or wait for the result.
- **Scheduled and Recurring Tasks**: Dispatch tasks to run at a specific time in the future using `at` or after a certain `delay`. Create recurring tasks that run `every` X seconds, for a specific number of `times`, or `until` a certain date.
- **Cancellable Tasks**: For long-running tasks, you can enable cooperative cancellation. By writing your task as a generator and using `yield` as a checkpoint, the task can be stopped gracefully from another process.
- **Synchronous and Asynchronous Results:** Block for a result with `.join()` or wait for it asynchronously with `.resolve()`.
- **Persistent Event Log:** Castor records task events in a BeaverDB log for inspection, while keeping a live channel for the interactive dashboard.
- **Inspection CLI:** List tasks, inspect one task, report stale tasks, view recent events, prune terminal tasks, and show stats.
- **Structured Errors:** Failed tasks store `error`, `error_type`, and `traceback` for easier debugging.
- **Reliable Backend:** Uses `beaver-db` for a simple and reliable file-based persistence layer.
- **CLI Worker:** A built-in command-line interface to run the worker server.

## CLI

The CLI entry point is `castor`. The old `castor module:manager` form is still accepted for backward compatibility and mapped to `castor run module:manager`.

```bash
# Run a worker
castor run my_app.main:manager --workers 4 --threads 8

# Run with interactive dashboard
castor run my_app.main:manager -i

# List tasks
castor tasks my_app.main:manager
castor tasks my_app.main:manager --status pending --json

# Inspect one task
castor task my_app.main:manager <task-id>

# Report stale running/pending tasks (report only, no automatic requeue)
castor stale my_app.main:manager --older-than 300

# Show recent persistent events
castor events my_app.main:manager -n 50
castor events my_app.main:manager --task <task-id>

# Prune terminal tasks and clean result queues/cancellation flags
castor prune my_app.main:manager
castor prune my_app.main:manager --older-than 3600

# Show task counts by status
castor stats my_app.main:manager --json
```

## Best-Effort Semantics

Castor is intentionally best-effort in this release:

- No automatic retries/backoff/dead-letter queue.
- No lease/heartbeat recovery and no automatic requeue of stale tasks.
- No exactly-once or at-least-once delivery guarantee.
- Cooperative cancellation only (`cancellable=True` tasks must `yield` checkpoints).

If a task has external side effects, make it idempotent at the application level.

## Observability

- **Live logs:** The interactive dashboard subscribes to Castor's live channel.
- **Persistent events:** Castor also writes events to a BeaverDB log (`castor_events`), queryable through `castor events ...`.
- **Stale report:** `castor stale ...` reports old running/pending tasks for operator inspection. It does not mutate or requeue them.
- **Stats:** `castor stats ...` returns task counts by status.

## Examples

The `examples/` directory contains runnable scripts:

- `examples/simple.py` - basic thread/process tasks and `.join()`.
- `examples/schedule.py` - delayed and recurring tasks.
- `examples/cancel.py` - cooperative cancellation.
- `examples/inspect_tasks.py` - submit tasks, inspect status/events/stats, and prune.

Run an example with a worker:

```bash
castor run examples.simple:manager
python examples/simple.py
```

## Development

```bash
uv sync --group dev
uv run --group dev pytest -q
```

### Notes on multiprocessing cleanup

Castor uses `ProcessPoolExecutor` with the `spawn` start method for process tasks. This is required because BeaverDB 2.x runs a background reactor thread, and `fork` is unsafe in that context.

When a worker process is terminated abruptly (for example, `kill <pid>` during manual smoke tests), Python's multiprocessing resource tracker may emit a warning at shutdown such as:

```text
UserWarning: resource_tracker: There appear to be leaked semaphore objects to clean up at shutdown
```

This is a cleanup warning from abrupt process termination, not a Castor task failure. In normal operation, stop workers with `Ctrl+C` or let the CLI/server shut down cleanly so executors and the BeaverDB connection are closed.

## Roadmap

Castor is actively being developed. Possible future improvements include:

- **Retries and Dead-Letter Queues**: Optional automatic retries with backoff and dead-letter handling.
- **Lease/Heartbeat Recovery**: Optional recovery for crashed workers with explicit delivery semantics.
- **Richer Metrics**: Latency histograms, worker metrics, and export formats.
- **More Integrations**: More examples for web frameworks and deployment patterns.

## License

MIT — see [LICENSE](LICENSE).
