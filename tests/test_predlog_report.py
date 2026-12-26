from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from scripts import predlog_report as R
from scripts import shadow_agreement as A

NOW = datetime(2026, 12, 26, tzinfo=timezone.utc)


def _frames():
    req = pd.DataFrame({
        "request_id": ["r1", "r2", "r3"], "received_at": [NOW] * 3, "endpoint": ["classify"] * 3,
        "service_mode": ["shadow"] * 3, "http_status": [200, 200, 400], "served_model": ["local", "local", None],
        "fallback_reason": [None, None, None], "total_latency_ms": [10.0, 30.0, 1.0],
        "oov_validation_percentile": [50.0, 99.0, np.nan], "operating_point": ["balanced"] * 3})
    runs = pd.DataFrame({
        "run_id": [1, 2, 3, 4], "request_id": ["r1", "r1", "r2", "r2"],
        "role": ["served", "shadow", "served", "shadow"], "model_name": ["local", "llm", "local", "llm"],
        "model_version": ["l1", "g1", "l1", "g1"], "operating_point": ["balanced"] * 4,
        "status": ["ok", "ok", "ok", "timeout"], "latency_ms": [5.0, 900.0, 6.0, 70000.0],
        "segments_total": [4, 4, 6, 6], "segments_not_classified": [0, 0, 0, 0], "service_mode": ["shadow"] * 4})
    clauses = pd.DataFrame({"run_id": [1, 1, 2, 2, 3], "segment_index": [0, 1, 0, 2, 0],
                            "label": ["Governing Law", "Insurance", "Governing Law", "Insurance", "Governing Law"]})
    return req, runs, clauses


def test_label_rates_use_scored_segments_of_served_runs():
    _, runs, clauses = _frames()
    rates = R.label_rates(runs, clauses).set_index("label")
    assert rates.loc["Governing Law", "flagged"] == 2 and rates.loc["Governing Law", "segments"] == 10
    assert rates.loc["Insurance", "rate"] == pytest.approx(0.1)


def test_drift_compares_against_validation_rates_and_flags_large_z():
    ref = pd.Series({"Governing Law": 0.01, "Insurance": 0.1})
    live = pd.DataFrame({"label": ["Governing Law", "Insurance"], "flagged": [50, 10]})
    out = R.drift(live, 100, ref, 10000)
    assert out.loc["Governing Law", "check"] == "check" and out.loc["Insurance", "check"] == ""
    assert out.loc["Insurance", "z"] == pytest.approx(0.0)


def test_drift_is_skipped_when_versions_differ():
    _, runs, clauses = _frames()
    out = R.drift_reports(runs, clauses, reference=lambda m: ("other", 100, pd.Series({"Governing Law": 0.1})))
    assert "differs" in next(iter(out.values()))["note"][0]


def test_report_covers_volume_latency_labels_and_vocabulary():
    req, runs, clauses = _frames()
    text = R.report(req, runs, clauses, reference=lambda m: ("l1", 1000, pd.Series({"Governing Law": 0.2,
                                                                                     "Insurance": 0.05})))
    for part in ("volume: per day", "request latency ms", "label distribution", "label drift, local balanced",
                 "share_above_p95"):
        assert part in text
    assert R.report(req.iloc[:0], runs, clauses) == "No requests logged in this window."


def _pairs():
    _, runs, _ = _frames()
    s, w = runs[runs.role == "served"].reset_index(drop=True), runs[runs.role == "shadow"].reset_index(drop=True)
    return pd.DataFrame({"request_id": s["request_id"], "operating_point": "balanced", "served_run": s["run_id"],
                         "served_model": "local", "segments_total": s["segments_total"], "shadow_run": w["run_id"],
                         "shadow_model": "llm", "shadow_status": w["status"], "shadow_latency_ms": w["latency_ms"],
                         "shadow_cost_usd": [0.01, 0.02], "shadow_not_classified": 0})


def test_kappa_by_hand():
    assert A.kappa(1, 1, 0, 2) == pytest.approx(0.5)
    assert np.isnan(A.kappa(0, 0, 0, 0))


def test_agreement_per_label_and_per_document():
    _, _, clauses = _frames()
    pairs = _pairs().iloc[:1]
    labels = A.label_agreement(pairs, clauses)
    assert labels.loc["Governing Law", "both"] == 1 and labels.loc["Governing Law", "positive_agreement"] == 1.0
    assert labels.loc["Insurance", "local_only"] == 1 and labels.loc["Insurance", "llm_only"] == 1
    docs = A.document_agreement(pairs, clauses).iloc[0]
    assert docs["identical_documents"] == 0 and docs["identical_segments"] == pytest.approx(2 / 4)
    assert docs["positive_agreement_all_labels"] == pytest.approx(2 / 4)


def test_agreement_report_excludes_late_answers_unless_asked():
    _, _, clauses = _frames()
    text = A.report(_pairs(), clauses)
    assert "timeout" in text and "shadow status in ok:" in text
    assert "shadow status in ok, timeout" in A.report(_pairs(), clauses, include_late=True)
    assert A.report(_pairs().iloc[:0], clauses) == "No shadow pairs logged in this window."
