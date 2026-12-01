# Observability and Inspection

Castor provides lightweight observability for local-first deployments.

## Live Logs

Workers publish log messages to a BeaverDB channel (`castor_logs`). The interactive dashboard uses this channel.

Run with dashboard:

```bash
castor run my_app.main:manager -i
```

## Persistent Events

Castor also writes events to a BeaverDB log (`castor_events`). This is useful for post-mortem inspection because it survives after the dashboard is closed.

CLI:

```bash
castor events my_app.main:manager -n 50
castor events my_app.main:manager --task <task-id> --json
```

Python:

```python
for event in manager.recent_events(limit=50):
    print(event.level, event.task, event.id, event.message)
```

## Task Inspection

List tasks:

```bash
castor tasks my_app.main:manager
castor tasks my_app.main:manager --status failed
```

Inspect one task:

```bash
castor task my_app.main:manager <task-id>
```

Task records include structured error fields when applicable:

- `error`
- `error_type`
- `traceback`

## Stale Task Report

`stale` reports tasks that appear old in `running` or `pending` state. It is report-only and does not requeue or mutate tasks.

```bash
castor stale my_app.main:manager --older-than 300
```

Use this as an operator signal. Because Castor is best-effort, a stale task may indicate a crashed worker or interrupted execution.

## Stats

```bash
castor stats my_app.main:manager
```

Returns counts for `pending`, `running`, `success`, `failed`, `cancelling`, and `total`.

## Prune

Prune removes terminal tasks and cleans associated result queues/cancellation flags.

```bash
castor prune my_app.main:manager
castor prune my_app.main:manager --older-than 3600
```
