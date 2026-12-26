import os
import time
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from src import config, predlog
from tests.test_service import TEXT
from tests.test_service_modes import PRIMARY, _llm, _local_loader

URL = os.environ.get("PREDLOG_TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="set PREDLOG_TEST_DATABASE_URL to a disposable Postgres database")


@pytest.fixture
def db():
    psycopg = pytest.importorskip("psycopg")
    with psycopg.connect(URL, autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS flagged_clause, model_run, prediction_request")
        yield conn


def test_shadow_requests_round_trip_through_postgres_into_both_reports(db, monkeypatch, tmp_path):
    from scripts import predlog_report, shadow_agreement
    from service import app as service_app

    monkeypatch.setattr(service_app, "_oov", lambda state: None)
    monkeypatch.setattr(config, "EVAL_DIR", tmp_path)
    monkeypatch.setattr(config, "SERVICE_PRIMARY_MODEL", PRIMARY)
    plog = predlog.PredictionLog(lambda: predlog.connect(URL))
    app = service_app.create_app(loader=_local_loader, mode="shadow", llm_loader=lambda: _llm(),
                                 log_factory=lambda: plog)
    with TestClient(app) as client:
        for _ in range(3):
            assert client.post("/classify", json={"text": TEXT, "model": PRIMARY}).status_code == 200
        assert client.post("/classify", json={"text": TEXT, "model": "nope"}).status_code == 400
        deadline = time.monotonic() + 10
        while plog.stats()["written"] < 7 and time.monotonic() < deadline:
            time.sleep(0.02)
    assert plog.stats()["written"] == 7 and plog.stats()["failed"] == 0

    stored = db.execute("SELECT count(*), count(input_text) FROM prediction_request").fetchone()
    assert stored == (4, 0)
    roles = dict(db.execute("SELECT role, count(*) FROM model_run GROUP BY role").fetchall())
    assert roles == {"served": 3, "shadow": 3}
    assert db.execute("SELECT count(*) FROM flagged_clause").fetchone()[0] == 12

    since = datetime.now(timezone.utc) - timedelta(hours=1)
    req, runs, clauses = predlog_report.load(db, since)
    text = predlog_report.report(req, runs, clauses, reference=lambda m: (_ for _ in ()).throw(FileNotFoundError()))
    assert "volume: per day" in text and "label distribution" in text
    pairs, shadow_clauses = shadow_agreement.load(db, since)
    assert len(pairs) == 3
    agreement = shadow_agreement.label_agreement(pairs, shadow_clauses)
    assert agreement.loc["Governing Law", "local_only"] == 6 and agreement.loc["Insurance", "llm_only"] == 6


def test_the_schema_can_be_applied_twice(db):
    with predlog.connect(URL) as conn:
        predlog.apply_schema(conn)
        predlog.apply_schema(conn)
    tables = {r[0] for r in db.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'").fetchall()}
    assert {"prediction_request", "model_run", "flagged_clause"} <= tables
