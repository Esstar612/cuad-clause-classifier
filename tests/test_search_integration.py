import os
import uuid

import pandas as pd
import pytest

from src import search

URL = os.environ.get("SEARCH_TEST_URL")
pytestmark = pytest.mark.skipif(not URL, reason="SEARCH_TEST_URL unset: no local Elasticsearch")

SEGMENTS = [
    (1, "1_0", "Supply", "The Supplier shall indemnify the Buyer against all losses, without limit."),
    (1, "1_1", "Supply", "This Agreement is governed by the laws of Delaware."),
    (2, "2_0", "License", "Licensor shall indemnify Licensee for third-party claims."),
    (3, "3_0", "Service", "Liability for indemnify obligations is unlimited and uncapped."),
]
FLAGS = {"1_0": ["Uncapped Liability"], "1_1": ["Governing Law"], "2_0": ["Cap On Liability"],
         "3_0": ["Uncapped Liability"]}


@pytest.fixture(scope="module")
def es():
    client = search.client_from_env({"SEARCH_URL": URL})
    index = f"test-{uuid.uuid4().hex[:8]}"
    segments = pd.DataFrame([{"segment_id": sid, "contract_id": cid, "contract_type": ct, "split": "test",
                              "seg_idx": int(sid.split("_")[1]), "start": 0, "end": len(t), "text": t,
                              "labels": []} for cid, sid, ct, t in SEGMENTS])
    contracts = pd.DataFrame([{"contract_id": c, "title": f"Contract {c}"} for c in (1, 2, 3)])
    preds = pd.DataFrame([{"segment_id": sid, "pred_labels": [{"label": lab, "confidence": 0.9} for lab in labs],
                           "model_name": "gemini", "model_version": "v3"} for sid, labs in FLAGS.items()])
    search.ensure_index(client, index)
    search.index_docs(client, index, search.cuad_docs(segments, contracts, preds))
    review = "Vendor will indemnify Customer.\n\nNo cap applies to this indemnity."
    result = {"model": "baseline", "model_version": "b1", "operating_point": "balanced", "segments": [
        {"start": 0, "end": 31, "labels": [{"label": "Uncapped Liability", "confidence": 0.6}]},
        {"start": 33, "end": len(review), "labels": []}]}
    search.index_docs(client, index, search.review_docs(review, result, title="Reviewed"))
    yield client, index
    client.indices.delete(index=index)
    client.close()


def test_label_and_text_filter(es):
    client, index = es
    out = search.search(client, index, q="indemnify", labels=["Uncapped Liability"])
    ids = {r["contract_id"] for r in out["results"]}
    assert ids == {"cuad-1", "cuad-3", search.review_contract_id(
        "Vendor will indemnify Customer.\n\nNo cap applies to this indemnity.")}
    assert out["total_contracts"] == 3
    assert all(any("<mark>" in h for h in m["highlights"]) for r in out["results"] for m in r["matches"])
    assert out["facets"]["labels"] == {"Uncapped Liability": 3}


def test_source_and_type_filters(es):
    client, index = es
    out = search.search(client, index, q="indemnify", sources=["cuad"], contract_types=["License"])
    assert [r["contract_id"] for r in out["results"]] == ["cuad-2"]
    assert out["results"][0]["matches"][0]["labels"] == ["Cap On Liability"]


def test_exact_phrase_and_stemming(es):
    client, index = es
    stemmed = search.search(client, index, q="losses limits")
    assert [r["contract_id"] for r in stemmed["results"]] == ["cuad-1"]
    assert search.search(client, index, q='"losses limits"')["total_segments"] == 0
    exact = search.search(client, index, q='"third-party claims"')
    assert [r["contract_id"] for r in exact["results"]] == ["cuad-2"]
    assert "<mark>" in exact["results"][0]["matches"][0]["highlights"][0]


def test_label_only_returns_leading_text(es):
    client, index = es
    out = search.search(client, index, labels=["Governing Law"])
    assert [r["contract_id"] for r in out["results"]] == ["cuad-1"]
    assert out["results"][0]["matches"][0]["highlights"] == [
        "This Agreement is governed by the laws of Delaware."]
