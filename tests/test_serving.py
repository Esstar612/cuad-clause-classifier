import threading
import time

import numpy as np

from src.infer import Predictor, Scored, ServiceBudget, ServiceUpstream
from src.segment import Segment
from src.serving import LLMRunner, attempt

LABELS = ["A", "B"]
SEGS = [Segment(0, 5, "one"), Segment(6, 11, "two")]


def _predictor(score, points=("balanced",)):
    return Predictor("llm", "llm-v1", LABELS, {p: {"A": 0.5, "B": 0.5} for p in points}, score)


def _ok(texts):
    return Scored(np.array([[0.9, 0.1]] * len(texts)), np.zeros(len(texts), bool), 1.0, 0.01)


def _raise(exc):
    def score(texts):
        raise exc
    return score


def test_attempt_ok_and_its_records():
    out = attempt(_predictor(_ok), SEGS, "balanced")
    assert out.ok and out.records[0]["labels"] == [{"label": "A", "confidence": 0.9}] and out.latency_ms >= 0


def test_attempt_statuses():
    assert attempt(_predictor(_ok), SEGS, "high_recall").status == "skipped"
    assert attempt(_predictor(_raise(ServiceBudget("cap"))), SEGS, "balanced").status == "budget"
    err = attempt(_predictor(_raise(ServiceUpstream("401"))), SEGS, "balanced")
    assert err.status == "error" and "ServiceUpstream: 401" in err.error

    def partial(texts):
        s = _ok(texts)
        s.unscored[1] = True
        return s

    bad = attempt(_predictor(partial), SEGS, "balanced")
    assert bad.status == "malformed" and "1 of 2" in bad.error and bad.records is not None


def test_call_times_out_and_a_busy_runner_skips():
    gate = threading.Event()

    def slow(texts):
        gate.wait(5)
        return _ok(texts)

    runner = LLMRunner(_predictor(slow), timeout_s=0.05, concurrency=1)
    out = runner.call(SEGS, "balanced")
    assert out.status == "timeout" and "0.05" in out.error
    busy = runner.call(SEGS, "balanced")
    assert busy.status == "skipped" and "busy" in busy.error
    gate.set()
    runner.close()


def test_shadow_runs_in_the_background_and_marks_late_answers():
    gate, done, finished = threading.Event(), [], threading.Event()

    def slow(texts):
        gate.wait(5)
        return _ok(texts)

    def collect(out):
        done.append(out)
        finished.set()

    runner = LLMRunner(_predictor(slow), timeout_s=0.01, concurrency=1)
    assert runner.shadow(SEGS, "balanced", collect) is True
    assert done == []
    assert runner.shadow(SEGS, "balanced", collect) is False and done[0].status == "skipped"
    finished.clear()
    time.sleep(0.05)
    gate.set()
    assert finished.wait(5)
    late = done[1]
    assert late.status == "timeout" and "answered after" in late.error and late.records is not None
    runner.close()
