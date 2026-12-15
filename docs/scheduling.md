# Scheduling and Repetition

Castor supports delayed and recurring task execution through `submit(...)` arguments.

## Delayed Execution

Run after a delay (seconds or `timedelta`):

```python
handle = my_task.submit("hello", delay=10)
```

Run at a specific datetime:

```python
from datetime import datetime, timedelta, timezone

run_at = datetime.now(timezone.utc) + timedelta(minutes=5)
handle = my_task.submit("hello", at=run_at)
```

`at` and `delay` cannot be used together.

## Repetition

Repeat every N seconds:

```python
handle = my_task.submit("heartbeat", every=30)
```

Limit repetitions:

```python
handle = my_task.submit("report", every=60, times=5)
```

Repeat until a datetime:

```python
from datetime import datetime, timedelta, timezone

until = datetime.now(timezone.utc) + timedelta(hours=1)
handle = my_task.submit("poll", every=10, until=until)
```

`times` and `until` require `every`.

## Semantics

- `submit(...)` returns a handle for the submitted task instance.
- Repeated tasks are re-enqueued by Castor after execution according to the configured schedule.
- Scheduling is best-effort. Worker crashes/restarts at unlucky times can affect timing or delivery.
- There is no cron parser; use `every`/`delay`/`at` with application logic for calendar schedules.

## Example

See `examples/schedule.py`:

```bash
castor run examples.schedule:manager
python examples/schedule.py
```
