import json

import numpy as np
import pandas as pd
import pytest

from scripts import error_analysis
from src import config
from src.predictions import to_prediction_frame, write_predictions

LABELS = ["A", "B"]
TRUE = [["A"], ["A"], [], ["B"]]
PRED = np.array([[1, 1], [0, 0], [1, 0], [0, 1]], dtype=bool)


def _write(tmp_path, monkeypatch, pairs):
    monkeypatch.setattr(config, "PREDICTIONS_DIR", tmp_path)
    monkeypatch.setattr(config, "EVAL_DIR", tmp_path)
    seg = pd.DataFrame({"segment_id": [f"1_{i}" for i in range(4)], "contract_id": 1, "split": "val",
                        "start": 0, "end": 1, "labels": TRUE})
    write_predictions(to_prediction_frame(seg, PRED.astype(float), PRED, LABELS, "m", "v1", 1.0, 0.0),
                      tmp_path / "m_val.parquet", LABELS)
    (tmp_path / "m.json").write_text(json.dumps({"model_version": "v1", "error_analysis_val": {
        "confused_pairs": pairs, "failing_labels": [], "samples": []}}))


def test_counts_split_errors_by_segment_kind(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch, [{"true": "A", "predicted": "B", "segments": 1}])
    c = error_analysis.counts("m")
    assert (c["fp"], c["fp_unlabeled"], c["fn"], c["fn_none"]) == (2, 1, 1, 1)
    assert c["pairs"][0, 1] == 1


def test_counts_stop_when_a_recorded_pair_differs(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch, [{"true": "A", "predicted": "B", "segments": 3}])
    with pytest.raises(SystemExit, match="confused pair"):
        error_analysis.counts("m")
