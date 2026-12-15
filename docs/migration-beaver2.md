# Beaver 2.x Migration

Castor 0.7.0 migrates from `beaver-db` 0.16.x to `beaver-db>=2.5,<3`.

## Summary

- Python requirement is now `>=3.12`.
- Beaver 2.x is the supported backend.
- Castor keeps best-effort execution semantics.
- CLI has new inspection commands; `castor module:manager` is still accepted as `castor run module:manager`.

## Code Changes in Castor

- Pydantic `BaseModel` models replace old Beaver `Model` usage.
- `TaskHandle.resolve()` uses `asyncio.to_thread(...)` instead of removed `queue.as_async()`.
- Process workers use `spawn` because Beaver 2.x runs a background reactor thread.
- Persistent event log (`castor_events`) added alongside live channel (`castor_logs`).
- Structured error fields added: `error_type`, `traceback`.
- Prune cleans result queues and cancellation flags.

## Database Compatibility

If you have existing Castor/Beaver 0.16.x database files, back them up before upgrading. Beaver 2.x has major internal changes; validate opening/migrating your existing DB in a controlled environment before production use.

If you are not using old Castor DB files, no data migration is needed.

## Operational Checklist

1. Upgrade Castor and dependencies.
2. Regenerate lockfile (`uv lock`) in controlled environments.
3. Run smoke tests with thread and process tasks.
4. Verify cancellation and scheduled tasks.
5. Verify CLI inspection commands (`tasks`, `stale`, `events`, `stats`).
6. Keep worker shutdown clean (`Ctrl+C`) to avoid multiprocessing cleanup warnings.
