# Castor Documentation

Castor is a minimalistic, embedded background task library for Python. It uses [BeaverDB](https://github.com/syalia-srl/beaver) as a local SQLite-backed persistence and coordination layer.

## Documentation

- [Getting Started](getting-started.md)
- [Tasks and Workers](tasks.md)
- [Scheduling and Repetition](scheduling.md)
- [Cancellation](cancellation.md)
- [CLI Reference](cli.md)
- [Python API Reference](api.md)
- [Observability and Inspection](observability.md)
- [Architecture](architecture.md)
- [Beaver 2.x Migration](migration-beaver2.md)
- [Troubleshooting](troubleshooting.md)

## Project Status

Castor 0.7.0 targets `beaver-db>=2.5,<3` and Python `>=3.12`.

Castor currently provides **best-effort** execution semantics:

- No automatic retries/backoff/dead-letter queue.
- No lease/heartbeat recovery and no automatic requeue of stale tasks.
- No exactly-once or at-least-once delivery guarantee.
- Cooperative cancellation only for tasks that explicitly yield checkpoints.

For side-effecting tasks, design idempotency at the application level.
