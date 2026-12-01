import time

from beaver import BeaverDB

from castor import Manager

db = BeaverDB("tasks.db")
manager = Manager(db)


@manager.task(mode="thread")
def send_email(recipient: str):
    """Simulate an I/O-bound task."""
    time.sleep(1)
    return {"recipient": recipient, "status": "sent"}


@manager.task(mode="thread", cancellable=True)
def long_job():
    """A cancellable task with checkpoints."""
    for i in range(10):
        time.sleep(1)
        yield
    return {"status": "done"}


if __name__ == "__main__":
    # Submit a couple of tasks
    h1 = send_email.submit("alice@example.com")
    h2 = long_job.submit()
    print(f"submitted={h1.id}")
    print(f"submitted={h2.id}")

    # Inspect task state
    print("\n--- stats ---")
    print(manager.stats())

    print("\n--- tasks ---")
    for t in manager.list_tasks():
        print(f"{t.id} {t.status} {t.task_name}")

    # Persistent events are written as workers process tasks.
    print("\n--- recent events ---")
    for e in manager.recent_events(limit=10):
        print(f"[{e.level}] {e.task} {e.message}")

    # Stale report is read-only (best-effort, no automatic requeue).
    print("\n--- stale report ---")
    for t in manager.stale_tasks(older_than_seconds=60):
        print(f"stale {t.id} {t.status} {t.task_name}")

    print("\nRun a worker in another terminal to process tasks:")
    print("castor run examples.inspect_tasks:manager")
