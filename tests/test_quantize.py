import json
from types import SimpleNamespace

import numpy as np
import pytest
import torch
from fastapi.testclient import TestClient
from transformers import BertConfig, BertForSequenceClassification, BertTokenizerFast

from src import config, infer, quantize
from src import transformer as T
from tests.test_transformer import WORDS


@pytest.fixture
def tiny(tmp_path):
    vocab = ["[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]"] + WORDS
    (tmp_path / "vocab.txt").write_text("\n".join(vocab))
    tok = BertTokenizerFast(vocab_file=str(tmp_path / "vocab.txt"))
    cfg = BertConfig(vocab_size=len(vocab), hidden_size=32, num_hidden_layers=2, num_attention_heads=2,
                     intermediate_size=37, max_position_embeddings=128, num_labels=3)
    torch.manual_seed(config.SEED)
    model = BertForSequenceClassification(cfg).eval()
    texts = [" ".join(WORDS[i:i + 4 + i]) for i in range(6)]
    return model, tok, texts


def test_int8_replaces_every_linear_layer_and_stays_close_to_fp32(tiny):
    model, tok, texts = tiny
    fp32, _, _ = T.predict_proba(model, tok, texts, on=quantize.CPU)
    q = quantize.quantize(model)
    assert not any(type(m) is torch.nn.Linear for m in q.modules())
    int8, _, _ = T.predict_proba(q, tok, texts, on=quantize.CPU)
    assert int8.shape == fp32.shape == (len(texts), 3)
    assert np.abs(int8 - fp32).max() < 0.05


def test_unknown_precision_is_refused():
    with pytest.raises(ValueError, match="precision"):
        quantize.load_tuned("fp16")


def test_bench_contracts_are_seeded_validation_contracts():
    import pandas as pd
    seg = pd.DataFrame({"contract_id": np.repeat(np.arange(40), 2),
                        "split": np.repeat(["val", "test"], 40), "text": "x"})
    a, b = quantize.bench_contracts(seg), quantize.bench_contracts(seg)
    assert [int(d["contract_id"].iloc[0]) for d in a] == [int(d["contract_id"].iloc[0]) for d in b]
    assert len(a) == config.QUANTIZE_BENCH_CONTRACTS and all((d["split"] == "val").all() for d in a)


def test_service_precision_defaults_to_fp32():
    assert config.service_settings({})["tuned_precision"] == "fp32"
    assert config.service_settings({"SERVICE_TUNED_PRECISION": "int8"})["tuned_precision"] == "int8"


def _fake_load(model, tok, version):
    art = infer.Artifacts("fp32-v", ["A", "B", "C"], {"A": 0.5, "B": 0.5, "C": 0.5})
    return lambda precision: (model, tok, art, version)


@pytest.mark.parametrize("precision", ["fp32", "int8"])
def test_tuned_predictor_carries_the_precision(tiny, monkeypatch, tmp_path, precision):
    model, tok, texts = tiny
    if precision == "int8":
        model = quantize.quantize(model)
    version = "fp32-v" + (quantize.INT8_SUFFIX if precision == "int8" else "")
    monkeypatch.setattr(quantize, "load_tuned", _fake_load(model, tok, version))
    monkeypatch.setattr(config, "SERVICE_DIR", tmp_path)
    monkeypatch.setattr(config, "SERVICE_TUNED_PRECISION", precision)
    p = infer._transformer_tuned()
    assert p.version == version and p.scores(texts).proba.shape == (len(texts), 3)
    assert p.eval_name == ("transformer-tuned-int8" if precision == "int8" else None)
    assert ("precision" in p.notes) == (precision == "int8")


def test_high_recall_thresholds_follow_the_fp32_version(tiny, monkeypatch, tmp_path):
    model, tok, _ = tiny
    (tmp_path / "transformer-tuned_thresholds_high_recall.json").write_text(json.dumps(
        {"model_version": "fp32-v", "thresholds": {"A": 0.1, "B": 0.1, "C": 0.1}, "below_target": []}))
    monkeypatch.setattr(quantize, "load_tuned", _fake_load(quantize.quantize(model), tok, "fp32-v|int8-dynamic"))
    monkeypatch.setattr(config, "SERVICE_DIR", tmp_path)
    p = infer._transformer_tuned("int8")
    assert "high_recall" in p.thresholds


def test_models_endpoint_reads_the_int8_evaluation(monkeypatch, tmp_path):
    from service import app as service_app
    scopes = {s: {"macro_f1": {"point": f}, "micro_f1": {"point": f}}
              for s, f in (("test | Rule A", 0.5), ("shift | Rule C", 0.4))}
    (tmp_path / "transformer-tuned-int8.json").write_text(json.dumps({"scopes": scopes}))
    stub = infer.Predictor("transformer-tuned", "v|int8-dynamic", ["A"], {"balanced": {"A": 0.5}},
                           lambda t: SimpleNamespace(), eval_name="transformer-tuned-int8")
    monkeypatch.setattr(service_app, "_oov", lambda state: None)
    monkeypatch.setattr(config, "EVAL_DIR", tmp_path)
    app = service_app.create_app(loader=lambda names: ({"transformer-tuned": stub}, {}))
    with TestClient(app) as c:
        held = c.get("/models").json()["served"]["transformer-tuned"]["held_out"]
    assert held["test | Rule A"]["macro_f1"] == 0.5
