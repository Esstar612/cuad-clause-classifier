from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass
from typing import Callable

from src.infer import Predictor, Scored, ServiceBudget, records


@dataclass
class Outcome:
    model_name: str
    model_version: str | None
    operating_point: str
    status: str
    error: str | None = None
    scored: Scored | None = None
    records: list[dict] | None = None
    latency_ms: float | None = None

    @property
    def ok(self) -> bool:
        return self.status == "ok"


def score_document(predictor: Predictor, segments, point: str) -> tuple[Scored, list[dict], float]:
    t0 = time.perf_counter()
    scored = predictor.scores([s.text for s in segments])
    return scored, records(segments, scored, predictor, point), 1000 * (time.perf_counter() - t0)


def attempt(predictor: Predictor, segments, point: str) -> Outcome:
    out = Outcome(predictor.name, predictor.version, point, "ok")
    if point not in predictor.thresholds:
        out.status, out.error = "skipped", f"{point} unavailable for {predictor.name}"
        return out
    t0 = time.perf_counter()
    try:
        out.scored, out.records, out.latency_ms = score_document(predictor, segments, point)
    except ServiceBudget as e:
        out.status, out.error = "budget", str(e)
    except Exception as e:
        out.status, out.error = "error", f"{type(e).__name__}: {e}"
    if out.latency_ms is None:
        out.latency_ms = 1000 * (time.perf_counter() - t0)
    if out.ok:
        bad = int(out.scored.unscored.sum())
        if bad:
            out.status, out.error = "malformed", f"{bad} of {len(segments)} segments had no parsable answer"
    return out


class LLMRunner:
    def __init__(self, predictor: Predictor, timeout_s: float, concurrency: int):
        self.predictor, self.timeout_s = predictor, timeout_s
        self._slots = threading.BoundedSemaphore(concurrency)
        self._pool = ThreadPoolExecutor(max_workers=concurrency, thread_name_prefix="llm")

    def _submit(self, segments, point: str, done: Callable[[Outcome], None] | None = None):
        if not self._slots.acquire(blocking=False):
            return None

        def task():
            try:
                out = attempt(self.predictor, segments, point)
            finally:
                self._slots.release()
            if done is not None:
                done(out)
            return out

        return self._pool.submit(task)

    def _busy(self, point: str) -> Outcome:
        return Outcome(self.predictor.name, self.predictor.version, point, "skipped",
                       "every LLM slot is busy")

    def call(self, segments, point: str) -> Outcome:
        fut = self._submit(segments, point)
        if fut is None:
            return self._busy(point)
        try:
            return fut.result(timeout=self.timeout_s)
        except FutureTimeout:
            return Outcome(self.predictor.name, self.predictor.version, point, "timeout",
                           f"no answer within {self.timeout_s:g} s", latency_ms=1000 * self.timeout_s)

    def shadow(self, segments, point: str, done: Callable[[Outcome], None]) -> bool:
        submitted = time.perf_counter()

        def judged(out: Outcome) -> None:
            waited = time.perf_counter() - submitted
            if out.ok and waited > self.timeout_s:
                out.status, out.error = "timeout", f"answered after {waited:.1f} s, over {self.timeout_s:g} s"
            done(out)

        if self._submit(segments, point, judged) is None:
            done(self._busy(point))
            return False
        return True

    def close(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)
