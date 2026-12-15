import asyncio
from datetime import datetime, timedelta, timezone

from beaver import BeaverDB

from castor import Manager
from castor.core import LogMessage, Task, TaskResult


def _db(tmp_path, name="tasks.db"):
    return BeaverDB(str(tmp_path / name))


def test_task_models_have_structured_error_fields():
    task = Task(
        id="t1",
        task_name="demo",
        status="failed",
        mode="thread",
        daemon=False,
        cancellable=False,
        args=[],
        kwargs={},
        enqueued_at=datetime.now(timezone.utc).isoformat(),
        error="boom",
        error_type="ValueError",
        traceback="trace",
    )
    result = TaskResult(id="t1", status="failed", error="boom", error_type="ValueError", traceback="trace")
    assert task.error_type == "ValueError"
    assert task.traceback == "trace"
    assert result.error_type == "ValueError"


def test_prune_cleans_result_queue_and_cancellation_flags(tmp_path):
    db = _db(tmp_path)
    mgr = Manager(db)
    t = Task(
        id="t1",
        task_name="demo",
        status="success",
        mode="thread",
        daemon=False,
        cancellable=False,
        args=[],
        kwargs={},
        enqueued_at=datetime.now(timezone.utc).isoformat(),
    )
    mgr._tasks[t.id] = t
    mgr._db.queue(f"results::{t.id}", model=TaskResult).put(TaskResult(id=t.id, status="success", result=1), priority=1)
    mgr._cancellation_flags[t.id] = True

    pruned = mgr.prune()

    assert pruned == 1
    assert mgr.get_task("t1") is None
    assert mgr._db.queue(f"results::{t.id}", model=TaskResult).peek() is None
    assert t.id not in mgr._cancellation_flags
    db.close()


def test_stale_tasks_reports_only(tmp_path):
    db = _db(tmp_path)
    mgr = Manager(db)
    old = (datetime.now(timezone.utc) - timedelta(seconds=600)).isoformat()
    mgr._tasks["t1"] = Task(
        id="t1",
        task_name="demo",
        status="running",
        mode="thread",
        daemon=False,
        cancellable=False,
        args=[],
        kwargs={},
        enqueued_at=old,
        started_at=old,
    )
    stale = mgr.stale_tasks(older_than_seconds=60)
    assert [t.id for t in stale] == ["t1"]
    assert mgr.get_task("t1").status == "running"
    db.close()


def test_recent_events_persisted(tmp_path):
    db = _db(tmp_path)
    mgr = Manager(db)
    mgr.info("hello", id="t1", task="demo")
    mgr.error("boom", id="t1", task="demo")
    events = mgr.recent_events(limit=10)
    assert len(events) == 2
    assert {e.level for e in events} == {"info", "error"}
    db.close()


def test_task_handle_join_and_resolve(tmp_path):
    db = _db(tmp_path)
    mgr = Manager(db)

    @mgr.task(mode="thread")
    def add(a, b):
        return a + b

    handle = add.submit(2, 3)
    # simulate worker completion
    task = mgr.get_task(handle.id)
    task.status = "success"
    task.result = 5
    mgr._tasks[task.id] = task
    mgr._db.queue(f"results::{task.id}", model=TaskResult).put(TaskResult(id=task.id, status="success", result=5), priority=1)

    assert handle.join(timeout=1) == 5
    # resolve on a fresh handle/result
    handle2 = add.submit(1, 1)
    task2 = mgr.get_task(handle2.id)
    task2.status = "success"
    task2.result = 2
    mgr._tasks[task2.id] = task2
    mgr._db.queue(f"results::{task2.id}", model=TaskResult).put(TaskResult(id=task2.id, status="success", result=2), priority=1)
    assert asyncio.run(handle2.resolve(timeout=1)) == 2
    db.close()
