# Changelog

All notable changes to Castor will be documented in this file.

## 0.8.0 - 2026-12-15

### Changed

- **BeaverDB 2.x migration:** Castor now targets `beaver-db>=2.5,<3` and Python `>=3.12`.
- **Pydantic v2 models:** Task, TaskResult, and LogMessage now use Pydantic `BaseModel`.
- **CLI structure:** Added multi-command CLI (`run`, `tasks`, `task`, `prune`, `stale`, `events`, `stats`). The old `castor module:manager` form is still accepted and mapped to `castor run module:manager`.
- **Process workers use spawn:** ProcessPoolExecutor now uses `spawn` context for compatibility with Beaver 2.x's reactor thread.

### Added

- **Structured errors:** `Task` and `TaskResult` include `error_type` and `traceback`.
- **Persistent event log:** Castor writes events to `castor_events` (BeaverDB log) while keeping live channel logs for the dashboard.
- **Inspection APIs:** `Manager.list_tasks()`, `stale_tasks()`, `recent_events()`, `stats()`, and `close()`.
- **Retention-aware prune:** `Manager.prune(older_than_seconds=...)` cleans terminal tasks, result queues, and cancellation flags.
- **CLI inspection commands:** `tasks`, `task`, `prune`, `stale`, `events`, `stats`.
- **Basic pytest regression tests:** `tests/test_basic.py`.
- **CI workflow:** GitHub Actions runs tests on Python 3.12 and 3.13.
- **License file:** added MIT `LICENSE`.
- **README badges:** updated repository links to `syalia-srl/castor` and added CI badge.

### Notes

- Version 0.8.0 is used because `castor-io` 0.7.0 was already published on PyPI from a separate line of development.

### Fixed

- **Async result handling:** `TaskHandle.resolve()` no longer depends on removed `queue.as_async()`; it uses `asyncio.to_thread(...)`.
- **Cancellation result status:** Failed/cancelled task results now use valid TaskStatus values (`failed`/`cancelling`) instead of invalid `error`.
- **Task lookup compatibility:** `Manager.get_task()` returns `None` for missing tasks under Beaver 2.x.
- **Clean shutdown:** CLI closes the manager/DB in `finally`; server stop is idempotent.

### Semantics

- Castor remains **best-effort** in this release: no automatic retries, no lease/heartbeat recovery, and no exactly-once/at-least-once delivery guarantees.
