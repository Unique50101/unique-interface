"""A bounded queue for long-running and streaming Python callbacks."""

import contextvars
from collections import deque
from copy import deepcopy
from concurrent.futures import CancelledError
from dataclasses import dataclass, field
from secrets import token_urlsafe
from threading import Condition, Event, Thread
from time import monotonic

_active = contextvars.ContextVar("unique_current_job", default=None)


def progress(value, description=""):
    job = _active.get()
    if job is None:
        raise RuntimeError("progress() requires a background job.")
    if job.stop.is_set():
        raise CancelledError()
    if not 0 <= value <= 1:
        raise ValueError("Progress must be from zero to one.")
    with job.condition:
        job.progress, job.message = float(value), str(description)


@dataclass
class Job:
    event: str
    inputs: list
    condition: Condition
    stop: Event = field(default_factory=Event)
    status: str = "waiting"
    progress: float = 0
    message: str = ""
    output: object = None
    revision: int = 0
    finished: float = 0


class Jobs:
    def __init__(self, app, *, workers=1, capacity=16, retention=300, on_complete=None):
        if not 1 <= workers <= capacity or retention <= 0:
            raise ValueError("Invalid queue limits.")
        self.app, self.capacity, self.retention = app, capacity, retention
        self.entries, self.waiting, self.lock = {}, deque(), Condition()
        self.on_complete = on_complete
        self.closed = False
        self.workers = [Thread(target=self._work, daemon=True) for _ in range(workers)]
        for thread in self.workers:
            thread.start()

    def submit(self, event, inputs):
        if event not in self.app.events or not isinstance(inputs, list):
            raise ValueError("Invalid event or inputs.")
        with self.lock:
            for key, job in list(self.entries.items()):
                if job.finished and monotonic() - job.finished > self.retention:
                    del self.entries[key]
            if (
                self.closed
                or sum(not j.finished for j in self.entries.values()) >= self.capacity
            ):
                raise OverflowError("Queue full.")
            while len(self.entries) >= self.capacity * 4:
                del self.entries[next(k for k, j in self.entries.items() if j.finished)]
            key = token_urlsafe(32)
            self.entries[key] = Job(event, inputs, self.lock)
            self.waiting.append(key)
            self.lock.notify()
            return key

    def poll(self, key):
        with self.lock:
            j = self.entries[key]
            return dict(
                status=j.status,
                progress=j.progress,
                message=j.message,
                outputs=j.output,
                revision=j.revision,
                position=self.waiting.index(key) + 1 if key in self.waiting else 0,
            )

    def cancel(self, key):
        with self.lock:
            j = self.entries[key]
            if j.finished:
                return
            j.stop.set()
            if key in self.waiting:
                self.waiting.remove(key)
                j.status, j.finished, j.inputs = "cancelled", monotonic(), []
            else:
                j.status = "cancelling"

    def _work(self):
        while True:
            with self.lock:
                self.lock.wait_for(lambda: self.closed or self.waiting)
                if self.closed:
                    return
                j = self.entries[self.waiting.popleft()]
                j.status = "running"
            token = _active.set(j)
            status = "failed"
            try:
                for result in self.app.stream(j.event, j.inputs):
                    with self.lock:
                        if j.stop.is_set():
                            raise CancelledError()
                        j.output, j.revision = deepcopy(result), j.revision + 1
                if self.on_complete and not j.stop.is_set():
                    self.on_complete(j.event, j.inputs, j.output)
                status = "done"
            except CancelledError:
                status = "cancelled"
            except Exception:
                status = "failed"
            finally:
                _active.reset(token)
                with self.lock:
                    j.status = "cancelled" if j.stop.is_set() else status
                    j.finished, j.inputs = monotonic(), []
                    if j.status == "done":
                        j.progress = 1

    def close(self):
        with self.lock:
            self.closed = True
            for key in list(self.entries):
                self.cancel(key)
            self.lock.notify_all()
