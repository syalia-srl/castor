# Cancellation

Castor supports **cooperative cancellation** for long-running tasks.

## Requirements

A cancellable task must:

1. Be declared with `cancellable=True`.
2. Be implemented as a generator.
3. `yield` periodically at safe checkpoints.

```python
import time


@manager.task(mode="thread", cancellable=True)
def long_report():
    for step in range(10):
        print(f"step {step}")
        time.sleep(1)
        yield  # cancellation checkpoint
    return {"status": "done"}
```

## Requesting Cancellation

```python
handle = long_report.submit()
handle.cancel()
```

`cancel()` sets a cancellation flag in BeaverDB. The worker checks it at checkpoints and marks the task as `cancelling`.

## Behavior

- Cancellation is cooperative, not forceful.
- If a task never yields, Castor cannot interrupt it cooperatively.
- Cancelled tasks end in `cancelling` status.
- `TaskHandle.join()` / `resolve()` raise an exception for `cancelling` tasks (with the cancellation error).

## Example

See `examples/cancel.py`:

```bash
castor run examples.cancel:manager
python examples/cancel.py
```
