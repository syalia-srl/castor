import importlib
import json
import sys
from typing import Optional

import typer

from .core import Manager
from .server import Server
from .ui import Dashboard

app = typer.Typer(add_completion=False, no_args_is_help=True)


def _load_manager(path: str) -> tuple[Manager, str]:
    try:
        module_path, variable_name = path.split(":", 1)
    except ValueError:
        typer.echo(f"Error: Invalid path '{path}'. Must be in 'module.path:variable' format.")
        raise typer.Exit(code=1)

    try:
        module = importlib.import_module(module_path)
    except ImportError as e:
        typer.echo(f"Error: Could not import module '{module_path}': {e}")
        raise typer.Exit(code=1)

    try:
        manager = getattr(module, variable_name)
    except AttributeError:
        typer.echo(f"Error: Variable '{variable_name}' not found in module '{module_path}'.")
        raise typer.Exit(code=1)

    if not isinstance(manager, Manager):
        typer.echo(f"Error: The variable '{path}' is not an instance of a Castor Manager.")
        raise typer.Exit(code=1)

    return manager, path


@app.command("run")
def run(
    path: str = typer.Argument(..., help="Import path to Manager, e.g. 'my_app.main:manager'"),
    workers: int = typer.Option(4, "--workers", "-w", help="Processes for CPU-bound tasks."),
    threads: int = typer.Option(8, "--threads", "-t", help="Threads for I/O-bound tasks."),
    interactive: bool = typer.Option(False, "--interactive", "-i", help="Run interactive dashboard."),
):
    """Starts a Castor worker to process background tasks."""
    manager, manager_path = _load_manager(path)
    server = Server(manager=manager, workers=workers, threads=threads, manager_path=manager_path)

    try:
        if interactive:
            ui = Dashboard(manager, server)
            ui.run()
        else:
            print("Starting server... Ctrl+C to stop.")
            server.serve()
    except KeyboardInterrupt:
        print("\nStopping server...")
    finally:
        server.stop()
        try:
            manager._db.close()
        except Exception:
            pass
        if not interactive:
            print("Done.")


@app.command("tasks")
def tasks_cmd(
    path: str = typer.Argument(..., help="Import path to Manager."),
    status: Optional[str] = typer.Option(None, "--status", "-s", help="Filter by status."),
    json_output: bool = typer.Option(False, "--json", help="Output JSON."),
):
    """List tasks known by the manager."""
    manager, _ = _load_manager(path)
    try:
        rows = manager.list_tasks(status=status)  # type: ignore[arg-type]
        if json_output:
            typer.echo(json.dumps([t.model_dump(mode="json") for t in rows], indent=2, ensure_ascii=False))
        else:
            for t in rows:
                typer.echo(f"{t.id} {t.status:10} {t.mode:7} {t.task_name}")
            typer.echo(f"total={len(rows)}")
    finally:
        try:
            manager._db.close()
        except Exception:
            pass


@app.command("task")
def task_cmd(
    path: str = typer.Argument(..., help="Import path to Manager."),
    task_id: str = typer.Argument(..., help="Task ID."),
    json_output: bool = typer.Option(False, "--json", help="Output JSON."),
):
    """Show one task by ID."""
    manager, _ = _load_manager(path)
    try:
        task = manager.get_task(task_id)
        if task is None:
            typer.echo(f"Task not found: {task_id}")
            raise typer.Exit(code=1)
        if json_output:
            typer.echo(json.dumps(task.model_dump(mode="json"), indent=2, ensure_ascii=False))
        else:
            for k, v in task.model_dump(mode="json").items():
                typer.echo(f"{k}: {v}")
    finally:
        try:
            manager._db.close()
        except Exception:
            pass


@app.command("prune")
def prune_cmd(
    path: str = typer.Argument(..., help="Import path to Manager."),
    older_than: Optional[float] = typer.Option(None, "--older-than", help="Only prune terminal tasks finished more than N seconds ago."),
):
    """Remove terminal tasks, their result queues, and cancellation flags."""
    manager, _ = _load_manager(path)
    try:
        count = manager.prune(older_than_seconds=older_than)
        typer.echo(f"pruned={count}")
    finally:
        try:
            manager._db.close()
        except Exception:
            pass


@app.command("stale")
def stale_cmd(
    path: str = typer.Argument(..., help="Import path to Manager."),
    older_than: float = typer.Option(300, "--older-than", help="Seconds before a task is considered stale."),
    json_output: bool = typer.Option(False, "--json", help="Output JSON."),
):
    """Report stale running/pending tasks. Best-effort: no automatic requeue."""
    manager, _ = _load_manager(path)
    try:
        rows = manager.stale_tasks(older_than_seconds=older_than)
        if json_output:
            typer.echo(json.dumps([t.model_dump(mode="json") for t in rows], indent=2, ensure_ascii=False))
        else:
            for t in rows:
                ref = t.started_at or t.execute_at or t.enqueued_at
                typer.echo(f"{t.id} {t.status:10} {t.task_name} ref={ref}")
            typer.echo(f"stale={len(rows)}")
    finally:
        try:
            manager._db.close()
        except Exception:
            pass


@app.command("events")
def events_cmd(
    path: str = typer.Argument(..., help="Import path to Manager."),
    limit: int = typer.Option(50, "--limit", "-n", help="Number of recent events."),
    task_id: Optional[str] = typer.Option(None, "--task", help="Filter by task ID."),
    json_output: bool = typer.Option(False, "--json", help="Output JSON."),
):
    """Show recent persistent Castor events."""
    manager, _ = _load_manager(path)
    try:
        rows = manager.recent_events(limit=limit, task_id=task_id)
        if json_output:
            typer.echo(json.dumps([e.model_dump(mode="json") for e in rows], indent=2, ensure_ascii=False))
        else:
            for e in rows:
                typer.echo(f"[{e.level}] {e.task or '-'} {e.id or '-'} {e.message}")
            typer.echo(f"events={len(rows)}")
    finally:
        try:
            manager._db.close()
        except Exception:
            pass


@app.command("stats")
def stats_cmd(
    path: str = typer.Argument(..., help="Import path to Manager."),
    json_output: bool = typer.Option(False, "--json", help="Output JSON."),
):
    """Show task counts by status."""
    manager, _ = _load_manager(path)
    try:
        counts = manager.stats()
        if json_output:
            typer.echo(json.dumps(counts, indent=2, ensure_ascii=False))
        else:
            for k, v in counts.items():
                typer.echo(f"{k}={v}")
    finally:
        try:
            manager._db.close()
        except Exception:
            pass


def main():
    # Backward compat: `castor module:manager ...` -> `castor run module:manager ...`
    known = {"run", "tasks", "task", "prune", "stale", "events", "stats", "--help", "-h"}
    if len(sys.argv) > 1:
        first = sys.argv[1]
        if first not in known and ":" in first:
            sys.argv.insert(1, "run")
    app()


if __name__ == "__main__":
    main()
