# Troubleshooting

## Process Tasks Stay Pending

**Symptom:** thread tasks run, process tasks remain `pending`.

**Cause:** BeaverDB 2.x runs a background reactor thread. `fork`-based process pools are unsafe in that context.

**Fix:** Castor 0.7.0 uses `ProcessPoolExecutor` with `spawn`. Ensure you are running updated Castor code and not overriding executor behavior.

## `TaskHandle.resolve()` or Async Issues

**Symptom:** errors around removed `as_async()`.

**Cause:** Beaver 0.x APIs are not compatible with Beaver 2.x.

**Fix:** Use Castor 0.7.0+ and `beaver-db>=2.5,<3`.

## Pydantic Validation Errors for TaskResult

**Symptom:** `ValidationError` for `TaskResult.status`.

**Cause:** invalid status values (for example `error`) are not allowed by Castor's status literal.

**Fix:** Use valid statuses: `pending`, `running`, `success`, `failed`, `cancelling`.

## Stale Tasks

**Symptom:** tasks remain `running` or `pending` for too long.

**Cause:** Castor is best-effort. Workers may have crashed or been interrupted.

**Fix:** inspect with:

```bash
castor stale my_app.main:manager --older-than 300
castor task my_app.main:manager <task-id>
castor events my_app.main:manager --task <task-id>
```

`stale` is report-only. Castor does not automatically requeue stale tasks.

## Multiprocessing Semaphore Leak Warning

**Symptom:** on abrupt worker termination, Python prints:

```text
UserWarning: resource_tracker: There appear to be leaked semaphore objects to clean up at shutdown
```

**Cause:** abrupt termination (`kill <pid>`, forced shutdown) can leave multiprocessing spawn resources uncleaned.

**Fix:** prefer `Ctrl+C` and let Castor CLI shut down cleanly. The warning is usually cosmetic in forced smoke-test teardown; it does not by itself indicate task data corruption.

## Database/WAL Cleanup During Manual Tests

When manually deleting SQLite files, remove all related files:

```bash
rm -f tasks.db tasks.db-shm tasks.db-wal
```

Removing only `tasks.db` can leave stale WAL/SHM files and cause confusing behavior.

## No Legacy DB Migration Needed

If you are not using old Castor/Beaver 0.16.x databases, no data migration is required. For old DBs, back up and validate before upgrade.
