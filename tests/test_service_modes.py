import threading

import numpy as np
import pytest
from fastapi.testclient import TestClient

from src import config
from src.infer import Predictor, Scored
from src.predlog import NullLog, PredictionLog, digest
from tests.test_service import LABELS, TEXT, _loader, _stub

PRIMARY = "stub"


class RecordingLog:
    enabled, store_text = True, False

    def __init__(self):
        self.requests, self.runs, self.shadow_done = [], [], threading.Event()

    def submit_request(self, req):
        self.requests.append(req)

    def submit_run(self, request_id, run):
        self.runs.append((request_id, run))
        self.shadow_done.set()

    def close(self, timeout=5.0):
        pass

    def stats(self):
        return {"enabled": True, "written": len(self.requests)}


def _llm_scores(unscored_last=False):
    def score(texts):
        n = len(texts)
        unscored = np.zeros(n, bool)
        unscored[-1] = unscored_last
        return Scored(np.array([[0.2, 0.95]] * n), unscored, 2.0, 0.004)
    return score


def _llm(score=None, points=("balanced",)):
    thr = {"Governing Law": 0.5, "Insurance": 0.5}
    return Predictor("gemini", "gemini-v1", LABELS, {p: thr for p in points}, score or _llm_scores(),
                     {"data": "document text is sent to Google"})


def _local_loader(names):
    ok, failed = _loader(names)
    ok[PRIMARY] = _stub(PRIMARY, lambda texts: Scored(np.array([[0.9, 0.0]] * len(texts)),
                                                     np.zeros(len(texts), bool), 1.0, 0.0))
    return ok, failed


@pytest.fixture
def make(monkeypatch, tmp_path):
    from service import app as service_app

    monkeypatch.setattr(service_app, "_oov", lambda state: None)
    monkeypatch.setattr(config, "EVAL_DIR", tmp_path)
    monkeypatch.setattr(config, "SERVICE_PRIMARY_MODEL", PRIMARY)
    monkeypatch.setattr(config, "SERVICE_LLM_TIMEOUT_S", 2.0)
    clients = []

    def build(mode, llm_loader=lambda: _llm(), plog=None):
        plog = plog if plog is not None else RecordingLog()
        app = service_app.create_app(loader=_local_loader, mode=mode, llm_loader=llm_loader,
                                     log_factory=lambda: plog)
        client = TestClient(app).__enter__()
        clients.append(client)
        return client, plog

    yield build
    for c in clients:
        c.__exit__(None, None, None)


def _post(client, model=PRIMARY, point="balanced"):
    return client.post("/classify", json={"text": TEXT, "model": model, "operating_point": point})


def test_local_mode_logs_the_request_hash_and_flagged_clauses_but_not_the_text(make):
    client, plog = make("local")
    body = _post(client).json()
    assert body["model"] == PRIMARY and "service_mode" not in body
    req = plog.requests[0]
    assert req.http_status == 200 and req.service_mode == "local" and req.served_model == PRIMARY
    assert req.input_sha256 == digest(TEXT) and req.input_chars == len(TEXT) and req.input_kind == "text"
    [run] = req.runs
    assert run.role == "served" and run.status == "ok" and run.segments_total == 2
    assert [c[3] for c in run.clauses] == ["Governing Law", "Governing Law"]


def test_rejected_requests_are_logged_with_their_status(make):
    client, plog = make("local")
    assert _post(client, model="nope").status_code == 400
    assert plog.requests[0].http_status == 400 and "unavailable" in plog.requests[0].error
    assert plog.requests[0].runs == []


def test_llm_mode_serves_the_llm(make):
    client, plog = make("llm")
    body = _post(client).json()
    assert body["model"] == "gemini" and body["requested_model"] == PRIMARY and body["service_mode"] == "llm"
    assert "fallback" not in body and body["segments"][0]["labels"][0]["label"] == "Insurance"
    req = plog.requests[0]
    assert req.served_model == "gemini" and [r.role for r in req.runs] == ["served"]
    assert req.runs[0].cost_usd == pytest.approx(0.004)


def test_llm_mode_applies_only_to_the_primary_model(make):
    client, plog = make("llm")
    body = _post(client, model="balanced-only").json()
    assert body["model"] == "balanced-only" and plog.requests[0].service_mode == "local"


@pytest.mark.parametrize("llm,status", [
    (lambda: _llm(_llm_scores(unscored_last=True)), "malformed"),
    (lambda: _llm(lambda texts: (_ for _ in ()).throw(RuntimeError("bad gateway"))), "error"),
])
def test_llm_failures_fall_back_to_the_local_model(make, llm, status):
    client, plog = make("llm", llm_loader=llm)
    body = _post(client).json()
    assert body["model"] == PRIMARY and body["fallback"]["status"] == status
    req = plog.requests[0]
    assert req.fallback_reason.startswith(status) and [r.role for r in req.runs] == ["llm_attempt", "served"]


def test_llm_timeout_falls_back(make, monkeypatch):
    gate = threading.Event()

    def slow(texts):
        gate.wait(5)
        return _llm_scores()(texts)

    monkeypatch.setattr(config, "SERVICE_LLM_TIMEOUT_S", 0.05)
    client, plog = make("llm", llm_loader=lambda: _llm(slow))
    body = _post(client).json()
    gate.set()
    assert body["model"] == PRIMARY and body["fallback"]["status"] == "timeout"
    assert plog.requests[0].runs[0].status == "timeout"


def test_llm_without_the_operating_point_falls_back(make):
    client, _ = make("llm")
    body = _post(client, point="high_recall").json()
    assert body["model"] == PRIMARY and body["fallback"]["status"] == "skipped"


def test_an_llm_that_fails_to_load_means_every_request_falls_back(make):
    def broken():
        raise RuntimeError("GEMINI_API_KEY is not set")

    client, _ = make("llm", llm_loader=broken)
    assert "GEMINI_API_KEY" in client.get("/health").json()["serving"]["llm_unavailable"]
    body = _post(client).json()
    assert body["model"] == PRIMARY and "GEMINI_API_KEY" in body["fallback"]["reason"]


def test_shadow_mode_serves_local_and_logs_the_llm_in_the_background(make):
    client, plog = make("shadow")
    body = _post(client).json()
    assert body["model"] == PRIMARY and body["service_mode"] == "shadow"
    assert plog.shadow_done.wait(5)
    req = plog.requests[0]
    rid, shadow = plog.runs[0]
    assert rid == req.request_id and shadow.role == "shadow" and shadow.model_name == "gemini"
    assert shadow.status == "ok" and {c[3] for c in shadow.clauses} == {"Insurance"}
    assert "also run gemini: document text is sent to Google" in client.get("/").text


def test_shadow_mode_without_a_database_does_not_call_the_llm(make):
    called = []
    client, _ = make("shadow", llm_loader=lambda: called.append(1), plog=NullLog())
    assert called == [] and "DATABASE_URL" in client.get("/health").json()["serving"]["llm_unavailable"]
    assert _post(client).status_code == 200


def test_a_database_outage_never_fails_a_prediction(make):
    def down():
        raise OSError("connection refused")

    plog = PredictionLog(down)
    client, _ = make("local", plog=plog)
    assert _post(client).status_code == 200
    assert plog.flush() and plog.stats()["failed"] == 1


def test_pdf_requests_are_logged_with_the_file_size(make):
    client, plog = make("local")
    r = client.post("/classify/pdf", files={"file": ("x.pdf", b"not a pdf", "application/pdf")},
                    data={"model": PRIMARY})
    assert r.status_code == 400
    req = plog.requests[0]
    assert req.input_kind == "pdf" and req.input_bytes == 9 and req.input_chars is None
    assert req.input_sha256 == digest(b"not a pdf")


def test_health_reports_the_mode_and_the_log(make):
    client, _ = make("shadow")
    info = client.get("/health").json()
    assert info["serving"]["mode"] == "shadow" and info["serving"]["llm_model"] == "gemini"
    assert info["prediction_log"]["enabled"] is True
