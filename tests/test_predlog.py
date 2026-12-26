import threading
from contextlib import contextmanager
from datetime import datetime, timezone

from src import predlog
from src.predlog import ModelRun, NullLog, PredictionLog, RequestLog, digest, open_log, run_from_records


class FakeCursor:
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=()):
        self.conn.statements.append((sql, params))
        if "RETURNING run_id" in sql:
            self.conn.next_id += 1

    def fetchone(self):
        return (self.conn.next_id,)

    def executemany(self, sql, rows):
        self.conn.statements.extend((sql, r) for r in rows)


class FakeConn:
    def __init__(self):
        self.statements, self.next_id, self.closed = [], 0, False

    @contextmanager
    def transaction(self):
        yield

    def cursor(self):
        return FakeCursor(self)

    def execute(self, sql, params=()):
        self.statements.append((sql, params))

    def close(self):
        self.closed = True


def _request(text="Governed by Delaware law.", runs=None):
    return RequestLog("00000000-0000-0000-0000-000000000001", datetime.now(timezone.utc), "classify", "local",
                      "stub", "balanced", "text", digest(text), len(text), None, text, 200, 12.5, runs=runs or [])


def _run():
    recs = [{"start": 0, "end": 10, "scored": True, "labels": [{"label": "Governing Law", "confidence": 0.9}]},
            {"start": 12, "end": 20, "scored": False, "labels": []}]
    return run_from_records("served", "stub", "v1", "balanced", recs, 3.0, 0.0)


def test_run_from_records_keeps_spans_scores_and_counts():
    run = _run()
    assert run.clauses == [(0, 0, 10, "Governing Law", 0.9)]
    assert run.segments_total == 2 and run.segments_not_classified == 1 and run.status == "ok"


def test_request_runs_and_clauses_are_written_without_text_by_default():
    conn = FakeConn()
    plog = PredictionLog(lambda: conn)
    plog.submit_request(_request(runs=[_run()]))
    assert plog.flush()
    sqls = [s for s, _ in conn.statements]
    assert sqls[0] == predlog.SCHEMA.read_text()
    assert [s.split()[2] for s in sqls[1:]] == ["prediction_request", "model_run", "flagged_clause"]
    request_params = dict(zip(predlog.REQUEST_COLUMNS, conn.statements[1][1]))
    assert request_params["input_text"] is None and request_params["input_chars"] == 25
    assert request_params["input_sha256"] == digest("Governed by Delaware law.")
    assert conn.statements[3][1] == (1, 0, 0, 10, "Governing Law", 0.9)
    assert plog.stats()["written"] == 1
    plog.close()


def test_text_is_kept_only_when_asked():
    conn = FakeConn()
    plog = PredictionLog(lambda: conn, store_text=True)
    plog.submit_request(_request())
    plog.flush()
    assert dict(zip(predlog.REQUEST_COLUMNS, conn.statements[1][1]))["input_text"] == "Governed by Delaware law."
    plog.close()


def test_a_shadow_run_is_written_against_its_request():
    conn = FakeConn()
    plog = PredictionLog(lambda: conn)
    plog.submit_run("rid", ModelRun("shadow", "gemini", "g1", "balanced", "timeout", "late"))
    plog.flush()
    assert conn.statements[1][1][:7] == ("rid", "shadow", "gemini", "g1", "balanced", "timeout", "late")
    plog.close()


def test_database_outage_never_raises_and_waits_before_reconnecting():
    attempts, now = [], [0.0]

    def down():
        attempts.append(1)
        raise OSError("connection refused")

    plog = PredictionLog(down, clock=lambda: now[0])
    for _ in range(3):
        plog.submit_request(_request())
    assert plog.flush()
    assert plog.stats()["failed"] == 3 and len(attempts) == 1
    now[0] = predlog.RECONNECT_AFTER_S + 1
    plog.submit_request(_request())
    plog.flush()
    assert len(attempts) == 2
    plog.close()


def test_a_failed_write_drops_the_connection_and_the_next_one_reconnects():
    conns = []

    class Broken(FakeConn):
        def cursor(self):
            raise RuntimeError("server closed the connection")

    def make():
        conns.append(Broken() if not conns else FakeConn())
        return conns[-1]

    plog = PredictionLog(make)
    plog.submit_request(_request())
    plog.flush()
    plog.submit_request(_request())
    plog.flush()
    assert conns[0].closed and len(conns) == 2 and plog.stats()["written"] == 1
    plog.close()


def test_a_full_queue_drops_records_instead_of_blocking():
    gate = threading.Event()

    def slow():
        gate.wait(5)
        return FakeConn()

    plog = PredictionLog(slow, queue_size=1)
    for _ in range(5):
        plog.submit_request(_request())
    assert plog.stats()["dropped"] >= 3
    gate.set()
    plog.close()


def test_logging_is_off_without_a_url():
    assert isinstance(open_log(None), NullLog) and open_log("").stats() == {"enabled": False}
