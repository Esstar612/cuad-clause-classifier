from unittest.mock import MagicMock

import pandas as pd
import pytest
from elasticsearch import ConnectionError as ESConnectionError
from fastapi.testclient import TestClient

from src import config, search
from tests.test_service import TEXT, _loader

ON = {"SEARCH_URL": "http://es:9200", "SEARCH_INDEX": "idx", "SEARCH_INDEX_REVIEWS": "1"}

RESPONSE = {
    "hits": {"total": {"value": 4}, "hits": [{
        "_score": 3.2,
        "_source": {"contract_id": "cuad-7", "title": "Supply Agreement", "contract_type": "Supply",
                    "source": "cuad", "split": "test", "model": "gemini"},
        "inner_hits": {"matches": {"hits": {"hits": [
            {"_score": 3.2, "_source": {"segment_id": "7_4", "seg_idx": 4, "start": 10, "end": 90,
                                        "labels": ["Uncapped Liability"], "predictions": []},
             "highlight": {"text": ["shall <mark>indemnify</mark> the Buyer"]}},
            {"_score": 1.1, "_source": {"segment_id": "7_9", "seg_idx": 9, "start": 200, "end": 260,
                                        "labels": ["Uncapped Liability"], "predictions": []},
             "highlight": {"text": ["no match fragment"], "text.exact": ["<mark>indemnify</mark> exactly"]}},
        ]}}},
    }]},
    "aggregations": {"contracts": {"value": 2},
                     "labels": {"buckets": [{"key": "Uncapped Liability", "doc_count": 4}]},
                     "contract_type": {"buckets": [{"key": "Supply", "doc_count": 3}]},
                     "source": {"buckets": [{"key": "cuad", "doc_count": 4}]}},
}


def test_settings_off_without_url():
    assert search.settings({})["url"] == ""
    assert search.client_from_env({}) is None
    assert search.settings(ON)["index_reviews"] is True


def test_client_pins_ca_fingerprint_or_file(monkeypatch):
    seen = []
    monkeypatch.setattr("elasticsearch.Elasticsearch", lambda url, **kw: seen.append((url, kw)))
    search.client_from_env({"SEARCH_URL": "https://es:9200", "SEARCH_API_KEY": "k", "SEARCH_CA_FINGERPRINT": "AB:CD"})
    search.client_from_env({"SEARCH_URL": "https://es:9200", "SEARCH_CA_CERTS": "/ca.crt"})
    search.client_from_env(ON)
    assert seen[0][1]["ssl_assert_fingerprint"] == "AB:CD" and seen[0][1]["api_key"] == "k"
    assert seen[1][1]["ca_certs"] == "/ca.crt" and "ssl_assert_fingerprint" not in seen[1][1]
    assert "ca_certs" not in seen[2][1] and "ssl_assert_fingerprint" not in seen[2][1]


def test_build_query_filters_and_text():
    body = search.build_query(q='indemnify "gross negligence"', labels=["Uncapped Liability", "Insurance"],
                              contract_types=["Supply"], page=3, size=500)
    must = body["query"]["bool"]["must"][0]["simple_query_string"]
    assert must["query"] == 'indemnify "gross negligence"'
    assert must["default_operator"] == "and" and must["quote_field_suffix"] == ".exact"
    filters = body["query"]["bool"]["filter"]
    assert {"term": {"labels": "Uncapped Liability"}} in filters and {"term": {"labels": "Insurance"}} in filters
    assert {"terms": {"contract_type": ["Supply"]}} in filters
    assert body["size"] == search.MAX_PAGE_SIZE and body["from_"] == 2 * search.MAX_PAGE_SIZE
    assert body["collapse"]["field"] == "contract_id"
    assert body["collapse"]["inner_hits"]["highlight"]["encoder"] == "html"


def test_build_query_without_text_matches_all():
    body = search.build_query(labels=["Insurance"])
    assert body["query"]["bool"]["must"] == [{"match_all": {}}]
    assert body["from_"] == 0


def test_parse_response_picks_marked_fragments():
    out = search.parse_response(RESPONSE, page=1, size=10)
    assert out["total_contracts"] == 2 and out["total_segments"] == 4
    [r] = out["results"]
    assert r["title"] == "Supply Agreement"
    assert [m["highlights"] for m in r["matches"]] == [["shall <mark>indemnify</mark> the Buyer"],
                                                       ["<mark>indemnify</mark> exactly"]]
    assert out["facets"]["labels"] == {"Uncapped Liability": 4}
    assert out["notices"] == list(search.NOTICES)


def test_cuad_docs_keep_predictions_and_lawyer_labels():
    segments = pd.DataFrame([
        {"segment_id": "7_0", "contract_id": 7, "contract_type": "Supply", "split": "test", "seg_idx": 0,
         "start": 0, "end": 5, "text": "Hello", "labels": ["Insurance"]},
        {"segment_id": "8_0", "contract_id": 8, "contract_type": "Supply", "split": "train", "seg_idx": 0,
         "start": 0, "end": 5, "text": "Other", "labels": []}])
    contracts = pd.DataFrame([{"contract_id": 7, "title": "Supply Agreement"}])
    preds = pd.DataFrame([{"segment_id": "7_0", "pred_labels": [{"label": "Insurance", "confidence": 0.8}],
                           "model_name": "gemini", "model_version": "v3"}])
    [doc] = list(search.cuad_docs(segments, contracts, preds))
    assert doc["_id"] == "cuad-gemini-7_0"
    src = doc["_source"]
    assert src["contract_id"] == "cuad-7" and src["title"] == "Supply Agreement"
    assert src["labels"] == ["Insurance"] and src["lawyer_labels"] == ["Insurance"]
    assert src["predictions"] == [{"label": "Insurance", "confidence": 0.8}]
    assert set(src) == set(search.MAPPINGS["properties"])


def test_review_docs_slice_text_and_match_mapping():
    text = "First clause.\n\nSecond clause."
    result = {"model": "stub", "model_version": "v1", "operating_point": "balanced", "segments": [
        {"start": 0, "end": 13, "labels": [{"label": "Insurance", "confidence": 0.7}]},
        {"start": 15, "end": 29, "labels": []}]}
    docs = list(search.review_docs(text, result, title="Mine"))
    assert [d["_source"]["text"] for d in docs] == ["First clause.", "Second clause."]
    assert docs[0]["_source"]["contract_id"] == search.review_contract_id(text)
    assert docs[0]["_source"]["labels"] == ["Insurance"] and docs[1]["_source"]["labels"] == []
    assert all(set(d["_source"]) == set(search.MAPPINGS["properties"]) for d in docs)


def test_ensure_index_creates_once():
    client = MagicMock()
    client.indices.exists.return_value = True
    search.ensure_index(client, "idx")
    client.indices.create.assert_not_called()
    search.ensure_index(client, "idx", recreate=True)
    client.indices.delete.assert_called_once_with(index="idx")
    client.indices.create.assert_called_once_with(index="idx", mappings=search.MAPPINGS, settings=search.SETTINGS)


def test_index_docs_raises_on_errors(monkeypatch):
    from elasticsearch import helpers
    monkeypatch.setattr(helpers, "bulk", lambda *a, **k: (1, [{"index": {"error": "bad"}}]))
    with pytest.raises(RuntimeError, match="1 documents failed"):
        search.index_docs(MagicMock(), "idx", [{"_id": "a", "_source": {}}])


def _client(monkeypatch, tmp_path, es, env=ON):
    from service import app as service_app
    monkeypatch.setattr(service_app, "_oov", lambda state: None)
    monkeypatch.setattr(search, "client_from_env", lambda env=None: es)
    monkeypatch.setattr(config, "EVAL_DIR", tmp_path)
    return TestClient(service_app.create_app(loader=_loader, search_env=env))


def test_search_off_returns_503(monkeypatch, tmp_path):
    with _client(monkeypatch, tmp_path, None, env={}) as c:
        assert c.get("/search", params={"q": "x"}).status_code == 503
        assert c.get("/search/status").json() == {"enabled": False, "reason": "SEARCH_URL is unset"}
        r = c.post("/classify", json={"text": TEXT, "model": "stub", "index": True})
        assert r.status_code == 403


def test_search_endpoint_passes_filters(monkeypatch, tmp_path):
    es = MagicMock()
    es.search.return_value = RESPONSE
    with _client(monkeypatch, tmp_path, es) as c:
        r = c.get("/search", params=[("q", "indemnify"), ("label", "Uncapped Liability"), ("source", "cuad"),
                                     ("size", "5")])
    assert r.status_code == 200
    assert r.json()["results"][0]["contract_id"] == "cuad-7"
    kwargs = es.search.call_args.kwargs
    assert kwargs["index"] == "idx" and kwargs["size"] == 5
    assert {"term": {"labels": "Uncapped Liability"}} in kwargs["query"]["bool"]["filter"]
    assert {"terms": {"source": ["cuad"]}} in kwargs["query"]["bool"]["filter"]


def test_search_backend_down_returns_503(monkeypatch, tmp_path):
    es = MagicMock()
    es.search.side_effect = ESConnectionError("refused")
    with _client(monkeypatch, tmp_path, es) as c:
        assert c.get("/search", params={"q": "x"}).status_code == 503
        assert "503" in c.get("/search/page", params={"q": "x"}).text


def test_search_page_renders_escaped_query(monkeypatch, tmp_path):
    es = MagicMock()
    es.search.return_value = RESPONSE
    with _client(monkeypatch, tmp_path, es) as c:
        page = c.get("/search/page", params={"q": "<script>", "label": "Uncapped Liability"}).text
    assert "&lt;script&gt;" in page and "<script>" not in page
    assert "shall <mark>indemnify</mark> the Buyer" in page


def test_classify_indexes_review_only_when_asked(monkeypatch, tmp_path):
    from elasticsearch import helpers
    es = MagicMock()
    es.indices.exists.return_value = True
    sent = []
    monkeypatch.setattr(helpers, "bulk", lambda client, actions, **k: (sent.extend(actions), (len(sent), []))[1])
    with _client(monkeypatch, tmp_path, es) as c:
        plain = c.post("/classify", json={"text": TEXT, "model": "stub"}).json()
        assert "search_index" not in plain and not sent
        r = c.post("/classify", json={"text": TEXT, "model": "stub", "index": True, "title": "Mine"}).json()
    assert r["search_index"] == {"contract_id": search.review_contract_id(TEXT), "segments": len(sent)}
    assert all(a["_index"] == "idx" and a["_source"]["source"] == "review" for a in sent)
    assert sent[0]["_source"]["labels"] == ["Governing Law"]


def test_classify_index_needs_server_opt_in(monkeypatch, tmp_path):
    with _client(monkeypatch, tmp_path, MagicMock(), env={**ON, "SEARCH_INDEX_REVIEWS": "0"}) as c:
        assert c.post("/classify", json={"text": TEXT, "model": "stub", "index": True}).status_code == 403
