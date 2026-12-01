# CLI Reference

Castor provides the `castor` command-line interface.

## Compatibility

The old form is still supported:

```bash
castor module:manager
```

It is mapped to:

```bash
castor run module:manager
```

## Commands

### `run`

Start a worker process.

```bash
castor run my_app.main:manager
castor run my_app.main:manager --workers 4 --threads 8
castor run my_app.main:manager -i
```

Options:

- `--workers, -w`: process pool size for CPU-bound tasks (default: 4).
- `--threads, -t`: thread pool size for I/O-bound tasks (default: 8).
- `--interactive, -i`: run the Rich dashboard.

### `tasks`

List tasks known by the manager.

```bash
castor tasks my_app.main:manager
castor tasks my_app.main:manager --status pending
castor tasks my_app.main:manager --json
```

### `task`

Inspect one task by ID.

```bash
castor task my_app.main:manager <task-id>
castor task my_app.main:manager <task-id> --json
```

### `stale`

Report stale running/pending tasks. This command is **report-only** and does not mutate or requeue tasks.

```bash
castor stale my_app.main:manager
castor stale my_app.main:manager --older-than 600
castor stale my_app.main:manager --json
```

### `events`

Show recent persistent Castor events.

```bash
castor events my_app.main:manager
castor events my_app.main:manager -n 100
castor events my_app.main:manager --task <task-id>
castor events my_app.main:manager --json
```

### `prune`

Remove terminal tasks (`success`, `failed`, `cancelling`) and clean their result queues/cancellation flags.

```bash
castor prune my_app.main:manager
castor prune my_app.main:manager --older-than 3600
```

### `stats`

Show task counts by status.

```bash
castor stats my_app.main:manager
castor stats my_app.main:manager --json
```
