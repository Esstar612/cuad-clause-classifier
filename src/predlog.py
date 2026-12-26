from __future__ import annotations

import argparse
import hashlib
import logging
import os
import queue
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

from src import config

SCHEMA = Path(__file__).with_name("predlog_schema.sql")
RECONNECT_AFTER_S = 30.0
log = logging.getLogger("predlog")


@dataclass
class ModelRun:
    role: str
    model_name: str
    model_version: str | None
    operating_point: str
    status: str
    error: str | None = None
    latency_ms: float | None = None
    cost_usd: float | None = None
    segments_total: int | None = None
    segments_not_classified: int | None = None
    clauses: list[tuple[int, int, int, str, float]] = field(default_factory=list)


@dataclass
class RequestLog:
    request_id: str
    received_at: datetime
    endpoint: str
    service_mode: str
    requested_model: str
    operating_point: str
    input_kind: str
    input_sha256: str
    input_chars: int | None
    input_bytes: int | None
    input_text: str | None
    http_status: int
    total_latency_ms: float
    error: str | None = None
    served_model: str | None = None
    fallback_reason: str | None = None
    oov_rate: float | None = None
    oov_validation_percentile: float | None = None
    runs: list[ModelRun] = field(default_factory=list)


def digest(data: str | bytes) -> str:
    return hashlib.sha256(data.encode("utf-8") if isinstance(data, str) else data).hexdigest()


def run_from_records(role: str, model_name: str, model_version: str | None, point: str, recs: list[dict],
                     latency_ms: float, cost_usd: float, status: str = "ok", error: str | None = None) -> ModelRun:
    clauses = [(i, r["start"], r["end"], lab["label"], lab["confidence"])
               for i, r in enumerate(recs) for lab in r["labels"]]
    return ModelRun(role, model_name, model_version, point, status, error, latency_ms, cost_usd,
                    len(recs), sum(not r["scored"] for r in recs), clauses)


REQUEST_COLUMNS = ("request_id", "received_at", "endpoint", "service_mode", "requested_model", "operating_point",
                   "input_kind", "input_sha256", "input_chars", "input_bytes", "input_text", "oov_rate",
                   "oov_validation_percentile", "http_status", "error", "served_model", "fallback_reason",
                   "total_latency_ms")
RUN_COLUMNS = ("request_id", "role", "model_name", "model_version", "operating_point", "status", "error",
               "latency_ms", "cost_usd", "segments_total", "segments_not_classified")
INSERT_REQUEST = (f"INSERT INTO prediction_request ({', '.join(REQUEST_COLUMNS)}) "
                  f"VALUES ({', '.join(['%s'] * len(REQUEST_COLUMNS))})")
INSERT_RUN = (f"INSERT INTO model_run ({', '.join(RUN_COLUMNS)}) "
              f"VALUES ({', '.join(['%s'] * len(RUN_COLUMNS))}) RETURNING run_id")
INSERT_CLAUSE = ("INSERT INTO flagged_clause (run_id, segment_index, span_start, span_end, label, score) "
                 "VALUES (%s, %s, %s, %s, %s, %s)")


def write_run(cur, request_id: str, run: ModelRun) -> None:
    cur.execute(INSERT_RUN, (request_id, *(getattr(run, c) for c in RUN_COLUMNS[1:])))
    run_id = cur.fetchone()[0]
    if run.clauses:
        cur.executemany(INSERT_CLAUSE, [(run_id, *c) for c in run.clauses])


def write_request(cur, req: RequestLog) -> None:
    cur.execute(INSERT_REQUEST, tuple(getattr(req, c) for c in REQUEST_COLUMNS))
    for run in req.runs:
        write_run(cur, req.request_id, run)


def connect(url: str):
    import psycopg
    return psycopg.connect(url, autocommit=True, connect_timeout=5)


def apply_schema(conn) -> None:
    with conn.transaction():
        conn.execute(SCHEMA.read_text())


class NullLog:
    enabled = False
    store_text = False

    def submit_request(self, req: RequestLog) -> None:
        pass

    def submit_run(self, request_id: str, run: ModelRun) -> None:
        pass

    def flush(self, timeout: float = 5.0) -> bool:
        return True

    def close(self, timeout: float = 5.0) -> None:
        pass

    def stats(self) -> dict:
        return {"enabled": False}


class PredictionLog:
    enabled = True

    def __init__(self, connect_fn: Callable[[], object], store_text: bool = False,
                 queue_size: int = config.PREDLOG_QUEUE_SIZE, clock: Callable[[], float] = time.monotonic):
        self.store_text = store_text
        self._connect, self._clock = connect_fn, clock
        self._queue: queue.Queue = queue.Queue(maxsize=queue_size)
        self._conn = None
        self._retry_at = 0.0
        self.written = self.failed = self.dropped = 0
        self._thread = threading.Thread(target=self._work, name="predlog", daemon=True)
        self._thread.start()

    def submit_request(self, req: RequestLog) -> None:
        if not self.store_text:
            req.input_text = None
        self._put(("request", req))

    def submit_run(self, request_id: str, run: ModelRun) -> None:
        self._put(("run", request_id, run))

    def _put(self, item) -> None:
        try:
            self._queue.put_nowait(item)
        except queue.Full:
            self.dropped += 1
            log.warning("prediction log queue full; %d records dropped so far", self.dropped)

    def _connection(self):
        if self._conn is not None and not self._conn.closed:
            return self._conn
        if self._clock() < self._retry_at:
            raise ConnectionError("database unavailable; waiting before reconnecting")
        try:
            conn = self._connect()
            apply_schema(conn)
        except Exception:
            self._retry_at = self._clock() + RECONNECT_AFTER_S
            raise
        self._conn = conn
        return conn

    def _write(self, item) -> None:
        conn = self._connection()
        with conn.transaction(), conn.cursor() as cur:
            if item[0] == "request":
                write_request(cur, item[1])
            else:
                write_run(cur, item[1], item[2])

    def _work(self) -> None:
        while True:
            item = self._queue.get()
            try:
                if item is None:
                    return
                self._write(item)
                self.written += 1
            except Exception as e:
                self.failed += 1
                log.warning("prediction log write failed (%d so far): %s: %s", self.failed, type(e).__name__, e)
                if self._conn is not None:
                    try:
                        self._conn.close()
                    except Exception:
                        pass
                    self._conn = None
            finally:
                self._queue.task_done()

    def flush(self, timeout: float = 5.0) -> bool:
        deadline = time.monotonic() + timeout
        while self._queue.unfinished_tasks and time.monotonic() < deadline:
            time.sleep(0.01)
        return not self._queue.unfinished_tasks

    def close(self, timeout: float = 5.0) -> None:
        self.flush(timeout)
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            pass
        self._thread.join(timeout)
        if self._conn is not None:
            self._conn.close()

    def stats(self) -> dict:
        return {"enabled": True, "store_text": self.store_text, "written": self.written, "failed": self.failed,
                "dropped": self.dropped, "queued": self._queue.qsize()}


def open_log(url: str | None = config.DATABASE_URL, store_text: bool = config.PREDLOG_STORE_TEXT):
    if not url:
        return NullLog()
    return PredictionLog(lambda: connect(url), store_text)


def database_url() -> str:
    from dotenv import load_dotenv
    load_dotenv()
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        raise SystemExit("DATABASE_URL is not set")
    return url


def main() -> None:
    parser = argparse.ArgumentParser(description="Prediction log schema")
    parser.add_argument("command", choices=["init"])
    parser.parse_args()
    with connect(database_url()) as conn:
        apply_schema(conn)
    print("prediction log schema applied")


if __name__ == "__main__":
    main()
