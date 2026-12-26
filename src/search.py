from __future__ import annotations

import hashlib
import os
from datetime import datetime, timezone

import pandas as pd

MAX_PAGE_SIZE = 50
MATCHES_PER_CONTRACT = 3
FRAGMENT_CHARS = 200
FACET_SIZE = 40
NOTICES = ("Clause types are model predictions, not lawyer review.",
           "A contract that is not returned is not cleared: no model finds every clause.")

MAPPINGS = {
    "dynamic": "strict",
    "properties": {
        "contract_id": {"type": "keyword"},
        "title": {"type": "text", "fields": {"raw": {"type": "keyword", "ignore_above": 512}}},
        "contract_type": {"type": "keyword"},
        "source": {"type": "keyword"},
        "split": {"type": "keyword"},
        "segment_id": {"type": "keyword"},
        "seg_idx": {"type": "integer"},
        "start": {"type": "integer"},
        "end": {"type": "integer"},
        "text": {"type": "text", "analyzer": "english",
                 "fields": {"exact": {"type": "text", "analyzer": "standard"}}},
        "labels": {"type": "keyword"},
        "lawyer_labels": {"type": "keyword"},
        "predictions": {"type": "object", "enabled": False},
        "model": {"type": "keyword"},
        "model_version": {"type": "keyword"},
        "operating_point": {"type": "keyword"},
        "indexed_at": {"type": "date"},
    },
}
SETTINGS = {"number_of_shards": 1, "auto_expand_replicas": "0-1"}


def settings(env=os.environ) -> dict:
    return {"url": env.get("SEARCH_URL", "").strip(),
            "index": env.get("SEARCH_INDEX", "clause-review-contracts").strip(),
            "api_key": env.get("SEARCH_API_KEY", "").strip() or None,
            "ca_fingerprint": env.get("SEARCH_CA_FINGERPRINT", "").strip() or None,
            "ca_certs": env.get("SEARCH_CA_CERTS", "").strip() or None,
            "index_reviews": env.get("SEARCH_INDEX_REVIEWS", "0") == "1"}


def client_from_env(env=os.environ):
    s = settings(env)
    if not s["url"]:
        return None
    from elasticsearch import Elasticsearch
    tls = {k: v for k, v in (("ssl_assert_fingerprint", s["ca_fingerprint"]), ("ca_certs", s["ca_certs"])) if v}
    return Elasticsearch(s["url"], api_key=s["api_key"], request_timeout=10, retry_on_timeout=True, max_retries=2,
                         **tls)


def ensure_index(client, index: str, recreate: bool = False) -> None:
    if client.indices.exists(index=index):
        if not recreate:
            return
        client.indices.delete(index=index)
    client.indices.create(index=index, mappings=MAPPINGS, settings=SETTINGS)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def cuad_docs(segments: pd.DataFrame, contracts: pd.DataFrame, predictions: pd.DataFrame):
    titles = contracts.set_index("contract_id")["title"].to_dict()
    preds = predictions.set_index("segment_id")
    model = preds["model_name"].iloc[0] if len(preds) else None
    indexed_at = _now()
    for s in segments.itertuples(index=False):
        if s.segment_id not in preds.index:
            continue
        p = preds.loc[s.segment_id]
        flags = [{"label": d["label"], "confidence": float(d["confidence"])} for d in p["pred_labels"]]
        yield {"_id": f"cuad-{model}-{s.segment_id}", "_source": {
            "contract_id": f"cuad-{s.contract_id}", "title": titles.get(s.contract_id, ""),
            "contract_type": s.contract_type, "source": "cuad", "split": s.split,
            "segment_id": s.segment_id, "seg_idx": int(s.seg_idx), "start": int(s.start), "end": int(s.end),
            "text": s.text, "labels": [f["label"] for f in flags], "lawyer_labels": list(s.labels),
            "predictions": flags, "model": model, "model_version": p["model_version"],
            "operating_point": "balanced", "indexed_at": indexed_at}}


def review_contract_id(text: str) -> str:
    return "review-" + hashlib.sha256(text.encode()).hexdigest()[:16]


def review_docs(text: str, result: dict, title: str | None = None, contract_type: str | None = None):
    cid = review_contract_id(text)
    indexed_at = _now()
    for i, r in enumerate(result["segments"]):
        flags = [{"label": f["label"], "confidence": float(f["confidence"])} for f in r["labels"]]
        yield {"_id": f"{cid}-{result['model']}-{result['operating_point']}-{i}", "_source": {
            "contract_id": cid, "title": title or "", "contract_type": contract_type or "Unknown",
            "source": "review", "split": None, "segment_id": f"{cid}_{i}", "seg_idx": i,
            "start": r["start"], "end": r["end"], "text": text[r["start"]:r["end"]],
            "labels": [f["label"] for f in flags], "lawyer_labels": [], "predictions": flags,
            "model": result["model"], "model_version": result["model_version"],
            "operating_point": result["operating_point"], "indexed_at": indexed_at}}


def index_docs(client, index: str, docs, refresh: bool = True) -> int:
    from elasticsearch import helpers
    ok, errors = helpers.bulk(client, ({"_index": index, **d} for d in docs), raise_on_error=False, chunk_size=500)
    if errors:
        raise RuntimeError(f"{len(errors)} documents failed to index, first: {errors[0]}")
    if refresh:
        client.indices.refresh(index=index)
    return ok


def build_query(q: str = "", labels=(), contract_types=(), sources=(), models=(), splits=(),
                page: int = 1, size: int = 10) -> dict:
    size = max(1, min(size, MAX_PAGE_SIZE))
    page = max(1, page)
    filters = [{"term": {"labels": lab}} for lab in labels]
    for field, values in (("contract_type", contract_types), ("source", sources), ("model", models),
                          ("split", splits)):
        if values:
            filters.append({"terms": {field: list(values)}})
    must = ([{"simple_query_string": {"query": q, "fields": ["text"], "default_operator": "and",
                                      "quote_field_suffix": ".exact"}}] if q.strip() else [])
    highlight = {"encoder": "html", "pre_tags": ["<mark>"], "post_tags": ["</mark>"],
                 "fields": {"text": {"fragment_size": FRAGMENT_CHARS, "number_of_fragments": 3,
                                     "no_match_size": FRAGMENT_CHARS},
                            "text.exact": {"fragment_size": FRAGMENT_CHARS, "number_of_fragments": 3}}}
    return {
        "query": {"bool": {"must": must or [{"match_all": {}}], "filter": filters}},
        "collapse": {"field": "contract_id", "inner_hits": {
            "name": "matches", "size": MATCHES_PER_CONTRACT, "sort": ["_score", {"seg_idx": "asc"}],
            "_source": ["segment_id", "seg_idx", "start", "end", "labels", "predictions"],
            "highlight": highlight}},
        "_source": ["contract_id", "title", "contract_type", "source", "split", "model", "model_version",
                    "operating_point"],
        "aggs": {"contracts": {"cardinality": {"field": "contract_id"}},
                 "labels": {"terms": {"field": "labels", "size": FACET_SIZE}},
                 "contract_type": {"terms": {"field": "contract_type", "size": FACET_SIZE}},
                 "source": {"terms": {"field": "source"}}},
        "from_": (page - 1) * size, "size": size, "track_total_hits": True,
    }


def _fragments(hit: dict) -> list[str]:
    hl = hit.get("highlight", {})
    for field in ("text", "text.exact"):
        if any("<mark>" in f for f in hl.get(field, [])):
            return hl[field]
    return hl.get("text", [])


def parse_response(resp: dict, page: int, size: int) -> dict:
    results = []
    for hit in resp["hits"]["hits"]:
        src = hit["_source"]
        matches = [{**m["_source"], "score": m.get("_score"), "highlights": _fragments(m)}
                   for m in hit.get("inner_hits", {}).get("matches", {}).get("hits", {}).get("hits", [])]
        results.append({**src, "score": hit.get("_score"), "matches": matches})
    aggs = resp.get("aggregations", {})
    facets = {k: {b["key"]: b["doc_count"] for b in aggs.get(k, {}).get("buckets", [])}
              for k in ("labels", "contract_type", "source")}
    return {"total_contracts": aggs.get("contracts", {}).get("value", len(results)),
            "total_segments": resp["hits"]["total"]["value"], "page": page, "size": size,
            "results": results, "facets": facets, "notices": list(NOTICES)}


def search(client, index: str, **params) -> dict:
    body = build_query(**params)
    resp = client.search(index=index, **body)
    return parse_response(dict(resp), max(1, params.get("page", 1)), body["size"])
