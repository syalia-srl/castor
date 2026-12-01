import asyncio
import types
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any, Callable, Dict, List, Literal, Optional

from beaver import BeaverDB
from pydantic import BaseModel

# --- Public API Models & Types ---

TaskStatus = Literal["pending", "running", "success", "failed", "cancelling"]
TaskMode = Literal["thread", "process"]


class Task(BaseModel):
    """Data model for a task's state, stored in the database."""

    id: str
    task_name: str
    status: TaskStatus
    mode: TaskMode
    daemon: bool
    cancellable: bool
    args: List[Any]
    kwargs: Dict[str, Any]
    enqueued_at: str
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    result: Any = None
    error: Optional[str] = None
    error_type: Optional[str] = None
    traceback: Optional[str] = None
    execute_at: Optional[str] = None
    execute_every: Optional[float] = None
    execute_times: Optional[int] = None
    execute_until: Optional[str] = None


class TaskResult(BaseModel):
    """Data model for a task's result, sent via a dedicated queue."""

    id: str
    status: TaskStatus
    error: Optional[str] = None
    error_type: Optional[str] = None
    traceback: Optional[str] = None
    result: Any = None


LogLevel = Literal["info", "error"]


class LogMessage(BaseModel):
    """Data model for log messages."""

    id: str | None = None
    task: str | None = None
    message: str
    level: LogLevel


class TaskHandle:
    """A user-facing handle to an enqueued task."""

    def __init__(self, task_id: str, manager: "Manager"):
        self._id = task_id
        self._manager = manager
        self._result_queue = self._manager._db.queue(
            f"results::{self._id}", model=TaskResult
        )

    @property
    def id(self) -> str:
        return self._id

    def status(self) -> TaskStatus:
        task_doc = self._manager.get_task(self._id)
        if task_doc is None:
            raise ValueError(f"Task with ID '{self._id}' not found.")
        return task_doc.status

    def cancel(self):
        """Requests the task to be cancelled by setting a flag with a TTL."""
        self._manager._cancellation_flags.set(self.id, True)

    def join(self, timeout: Optional[float] = None) -> Any:
        try:
            item = self._result_queue.get(timeout=timeout)
            result_payload = item.data
            if result_payload.status in ("failed", "cancelling"):
                raise Exception(
                    result_payload.error
                    or "Task failed without a specific error message."
                )
            return result_payload.result
        except TimeoutError:
            raise TimeoutError(
                f"Timed out after {timeout}s waiting for task '{self.id}' to complete."
            )

    async def resolve(self, timeout: Optional[float] = None) -> Any:
        item = await asyncio.to_thread(self._result_queue.get, True, timeout)
        result_payload = item.data
        if result_payload.status in ("failed", "cancelling"):
            raise Exception(
                result_payload.error or "Task failed without a specific error message."
            )
        return result_payload.result

    def __bool__(self) -> bool:
        current_status = self.status()
        return current_status in ["success", "failed"]

    def __repr__(self) -> str:
        try:
            status = self.status()
        except Exception:
            status = "unknown"
        return f"<TaskHandle(id='{self.id}', status='{status}')>"


# --- Internal Classes for the Proxy Pattern ---


class _BoundTask:
    """Internal object that represents a task function bound to a specific manager."""

    def __init__(
        self,
        manager: "Manager",
        task_name: str,
        mode: TaskMode,
        daemon: bool,
        cancellable: bool,
        callable,
    ):
        self.callable = callable
        self.task_name = task_name
        self.mode = mode
        self.daemon = daemon
        self.cancellable = cancellable  # <--- NEW
        self.manager = manager

    def __call__(self, *args, **kwargs):
        return self.callable(*args, **kwargs)

    def submit(self, *args, **kwargs) -> TaskHandle:
        # This is just a pass-through to the manager's internal submit logic.
        return self.manager._create_and_submit_task(self, *args, **kwargs)


class TaskProxy:
    """A lightweight, unbound proxy for a task function."""

    def __init__(
        self, func: Callable, mode: TaskMode, daemon: bool, cancellable: bool
    ):  # <--- MODIFIED
        self.callable = func
        self.mode = mode
        self.daemon = daemon
        self.cancellable = cancellable  # <--- NEW
        self.task_name = func.__name__
        self._bound_task: Optional[_BoundTask] = None

    def _bind(self, manager: "Manager"):
        """Binds this proxy to a manager, making it live."""
        self._bound_task = _BoundTask(
            manager=manager,
            task_name=self.task_name,
            mode=self.mode,
            daemon=self.daemon,
            cancellable=self.cancellable,  # <--- NEW
            callable=self.callable,
        )
        # Add the raw function to the manager's registry for the worker to find.
        manager._registry[self.task_name] = self.callable

    def submit(
        self,
        *args,
        at: datetime | None = None,
        delay: timedelta | int | None = None,
        every: timedelta | int | None = None,
        times: int | None = None,
        until: datetime | None = None,
        **kwargs,
    ) -> TaskHandle:
        """Submits the task for execution via the bound manager."""
        if self._bound_task is None:
            raise RuntimeError(
                f"Task '{self.task_name}' has not been bound to a Manager instance. "
                "Did you forget to pass the task module to the Manager constructor "
                "or use the @manager.task decorator?"
            )
        return self._bound_task.submit(
            *args, at=at, delay=delay, every=every, times=times, until=until, **kwargs
        )


# --- Public Decorator for "Decoupled Mode" ---


def task(
    mode: TaskMode, daemon: bool = False, cancellable: bool = False
) -> Callable[[Callable], TaskProxy]:
    """
    Decorator to define a task for 'Decoupled Mode'.
    This creates a lightweight, unbound proxy that must be bound to a Manager
    at application startup.
    """

    def decorator(func: Callable) -> TaskProxy:
        return TaskProxy(func, mode, daemon, cancellable)

    return decorator


# --- The Central Manager Class ---


class Manager:
    """
    The central object for managing, binding, and dispatching tasks.
    """

    def __init__(self, db: BeaverDB, tasks: Optional[List[Any]] = None):
        self._db = db
        self._tasks = self._db.dict("castor_tasks", model=Task)
        self._pending_tasks = self._db.queue("castor_pending_tasks")
        self._scheduled_tasks = self._db.queue("castor_scheduled_tasks")
        self._cancellation_flags = self._db.dict("castor_cancellation_flags")
        self._registry: Dict[str, Callable] = {}
        self._logs = self._db.channel("castor_logs", model=LogMessage)
        self._events = self._db.log("castor_events", model=LogMessage)

        if tasks:
            self.bind(tasks)

    def bind(self, tasks_or_modules: List[Any]):
        """
        Scans modules or lists for TaskProxy objects and binds them to this
        manager instance, making them ready for submission.
        """
        for item in tasks_or_modules:
            if isinstance(item, types.ModuleType):
                for attr in (getattr(item, name) for name in dir(item)):
                    if isinstance(attr, TaskProxy):
                        attr._bind(self)
            elif isinstance(item, TaskProxy):
                item._bind(self)

    def task(
        self, mode: TaskMode, daemon: bool = False, cancellable: bool = False
    ) -> Callable[[Callable], TaskProxy]:  # <--- MODIFIED
        """
        Decorator for 'Simple Mode'. Creates a task and immediately binds it
        to this manager instance. Ideal for single-file scripts.
        """

        def decorator(func: Callable) -> TaskProxy:
            proxy = task(mode=mode, daemon=daemon, cancellable=cancellable)(
                func
            )  # <--- MODIFIED
            self.bind([proxy])
            return proxy

        return decorator

    def _create_and_submit_task(
        self,
        bound_task: _BoundTask,
        *args,
        at: datetime | None = None,
        delay: timedelta | int | None = None,
        every: timedelta | int | None = None,
        times: int | None = None,
        until: datetime | None = None,
        **kwargs,
    ) -> TaskHandle:
        if at and delay:
            raise ValueError("Cannot specify both 'at' and 'delay'.")
        if (times or until) and not every:
            raise ValueError("'times' and 'until' require 'every' to be set.")

        task_id = str(uuid.uuid4())
        enqueued_time = datetime.now(timezone.utc)
        execute_at_time = enqueued_time

        if at:
            execute_at_time = at
        elif delay:
            delay_seconds = (
                delay.total_seconds() if isinstance(delay, timedelta) else delay
            )
            execute_at_time = enqueued_time + timedelta(seconds=delay_seconds)

        task_payload = Task(
            id=task_id,
            task_name=bound_task.task_name,
            mode=bound_task.mode,
            daemon=bound_task.daemon,
            cancellable=bound_task.cancellable,
            status="pending",
            args=list(args),
            kwargs=kwargs,
            enqueued_at=enqueued_time.isoformat(),
            execute_at=execute_at_time.isoformat(),
        )

        if every:
            every_seconds = float(
                every.total_seconds() if isinstance(every, timedelta) else every
            )
            task_payload.execute_every = every_seconds
            task_payload.execute_times = times
            task_payload.execute_until = until.isoformat() if until else None

        return self.submit(task_payload, execute_at_time)

    def submit(self, task: Task, at: datetime):
        self._tasks[task.id] = task
        ts = at.timestamp()
        if at > datetime.now(timezone.utc):
            self._scheduled_tasks.put(task.id, ts)
        else:
            self._pending_tasks.put(task.id, priority=0)
        return TaskHandle(task.id, self)

    def get_task(self, task_id: str) -> Optional[Task]:
        try:
            return self._tasks.get(task_id)
        except KeyError:
            return None

    def get_callable(self, task_name: str) -> Callable:
        return self._registry[task_name]

    def is_cancelled(self, task_id: str) -> bool:
        """Checks if a cancellation flag has been set for the task."""
        return task_id in self._cancellation_flags

    def _record_event(self, level: LogLevel, msg: str, id: str | None = None, task: str | None = None):
        event = LogMessage(id=id, task=task, message=msg, level=level)
        try:
            self._logs.publish(event)
        except Exception:
            pass
        try:
            self._events.log(event)
        except Exception:
            pass

    def info(self, msg: str, id: str | None = None, task: str | None = None):
        self._record_event("info", msg, id=id, task=task)

    def error(self, msg: str, id: str | None = None, task: str | None = None):
        self._record_event("error", msg, id=id, task=task)

    def prune(self, older_than_seconds: float | None = None):
        """
        Deletes terminal tasks ('success', 'failed', 'cancelling').
        Also clears per-task result queues and cancellation flags to avoid unbounded growth.
        If older_than_seconds is provided, only prunes tasks finished before that cutoff.
        """
        terminal_statuses = {"success", "failed", "cancelling"}
        cutoff = None
        if older_than_seconds is not None:
            cutoff = datetime.now(timezone.utc) - timedelta(seconds=older_than_seconds)

        tasks_to_delete = []
        for task_id, task in self._tasks.items():
            if task.status not in terminal_statuses:
                continue
            if cutoff is not None:
                ref = task.finished_at or task.enqueued_at
                try:
                    ref_dt = datetime.fromisoformat(ref)
                except Exception:
                    continue
                if ref_dt >= cutoff:
                    continue
            tasks_to_delete.append(task_id)

        for task_id in tasks_to_delete:
            del self._tasks[task_id]
            try:
                self._db.queue(f"results::{task_id}", model=TaskResult).clear()
            except Exception:
                pass
            try:
                if task_id in self._cancellation_flags:
                    del self._cancellation_flags[task_id]
            except Exception:
                pass

        return len(tasks_to_delete)

    def list_tasks(self, status: TaskStatus | None = None) -> list[Task]:
        """Returns tasks, optionally filtered by status."""
        tasks = list(self._tasks.values())
        if status is not None:
            tasks = [t for t in tasks if t.status == status]
        return sorted(tasks, key=lambda t: t.enqueued_at)

    def stale_tasks(self, older_than_seconds: float = 300) -> list[Task]:
        """
        Reports running/pending tasks that look stale. Best-effort only:
        this does not requeue or mutate tasks.
        """
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=older_than_seconds)
        stale: list[Task] = []
        for task in self._tasks.values():
            if task.status == "running":
                ref = task.started_at or task.enqueued_at
            elif task.status == "pending":
                ref = task.execute_at or task.enqueued_at
            else:
                continue
            try:
                ref_dt = datetime.fromisoformat(ref)
            except Exception:
                continue
            if ref_dt < cutoff:
                stale.append(task)
        return sorted(stale, key=lambda t: t.enqueued_at)

    def recent_events(self, limit: int = 50, task_id: str | None = None) -> list[LogMessage]:
        """Returns recent persistent events, newest last."""
        try:
            entries = self._events.range(limit=limit)
        except Exception:
            return []
        events: list[LogMessage] = []
        for entry in entries:
            data = entry.data
            msg = None
            if isinstance(data, LogMessage):
                msg = data
            elif isinstance(data, dict):
                try:
                    msg = LogMessage.model_validate(data)
                except Exception:
                    pass
            if msg is None:
                continue
            if task_id is not None and msg.id != task_id:
                continue
            events.append(msg)
        return events

    def stats(self) -> dict[str, int]:
        """Returns task counts by status. Best-effort snapshot."""
        counts = {s: 0 for s in ["pending", "running", "success", "failed", "cancelling"]}
        for task in self._tasks.values():
            counts[task.status] = counts.get(task.status, 0) + 1
        counts["total"] = sum(counts.values())
        return counts

    def close(self):
        """Closes the underlying BeaverDB."""
        try:
            self._db.close()
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
