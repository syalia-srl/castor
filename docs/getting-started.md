# Getting Started

## Requirements

- Python `>=3.12`
- `beaver-db>=2.5,<3` (installed as a Castor dependency)

## Installation

```bash
pip install castor-io
```

For local development in this repository:

```bash
uv sync --group dev
uv run --group dev pytest -q
```

## Basic Concept

Castor has two separate roles:

1. **Producer**: your application code defines tasks and submits them.
2. **Worker**: a separate process runs `castor run ...` and executes queued tasks.

Both sides communicate through the same BeaverDB SQLite file.

## Minimal Example

Create `my_script.py`:

```python
import time
from beaver import BeaverDB
from castor import Manager

db = BeaverDB("tasks.db")
manager = Manager(db)


@manager.task(mode="thread")
def send_email(recipient: str):
    print(f"Sending email to {recipient}...")
    time.sleep(2)
    return {"recipient": recipient, "status": "sent"}


if __name__ == "__main__":
    handle = send_email.submit("alice@example.com")
    print("task_id=", handle.id)
    print("result=", handle.join(timeout=10))
```

Run the worker in one terminal:

```bash
castor run my_script:manager
```

Run the script in another terminal:

```bash
python my_script.py
```

## Decoupled Example

For larger applications, define tasks in one module and bind them to a manager in another.

`tasks.py`:

```python
from castor import task


@task(mode="thread")
def send_email(recipient: str):
    return {"recipient": recipient, "status": "sent"}
```

`main.py`:

```python
from beaver import BeaverDB
from castor import Manager
import tasks

db = BeaverDB("tasks.db")
manager = Manager(db, tasks=[tasks])
```

Run the worker:

```bash
castor run main:manager
```

## Next Steps

- [Tasks and Workers](tasks.md)
- [CLI Reference](cli.md)
- [Observability and Inspection](observability.md)
