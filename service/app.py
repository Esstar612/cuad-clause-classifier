"""Review service (Step 7): contract text or PDF in, flagged clauses out, for a lawyer to check.

  uvicorn service.app:app --port 8000 --workers 1

One worker, so the DeepSeek spend ledger has one owner. Nothing here tunes or changes a model.
"""

from __future__ import annotations

import html
import json
import logging
import os
import time
import uuid
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone

from elasticsearch import ApiError, TransportError
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from scipy.stats import percentileofscore

from src import config, search
from src.infer import DEEPSEEK, ServiceBudget, ServiceUpstream, llm_predictor, load_predictors
from src.pdf_text import PdfError, extract
from src.predlog import ModelRun, RequestLog, digest, open_log, run_from_records
from src.segment import segment_text
from src.service_reference import oov_rate
from src.serving import LLMRunner, Outcome, score_document

log = logging.getLogger("service")

POINTS = {"balanced": "Rule B thresholds, tuned on validation for F1",
          "high_recall": (f"thresholds lowered toward at least {config.HIGH_RECALL_TARGET:.0%} recall per clause type, "
                          "never above balanced; recall was measured on validation, where the thresholds were tuned, "
                          "and is not a guarantee on new contracts")}
NOTICES = ("Every flag is a suggestion for a lawyer to check; none is a decision.",
           "Unflagged text is not cleared: no model here finds every clause.",
           "Segments marked \"not classified\" were not scored and must be read.")
CONTAMINATION = ("CUAD has been public since 2021, so this model may have seen the evaluation contracts "
                 "in training; its scores may be optimistic on unseen contracts.")


class ClassifyRequest(BaseModel):
    text: str
    model: str
    operating_point: str = "balanced"
    index: bool = False
    title: str | None = None
    contract_type: str | None = None


def _model_info(name: str, predictor) -> dict:
    info = {"version": predictor.version, "operating_points": sorted(predictor.thresholds),
            "notes": predictor.notes}
    path = config.EVAL_DIR / f"{predictor.eval_name or name}.json"
    if path.exists():
        scopes = json.loads(path.read_text())["scopes"]
        info["held_out"] = {scope: {m: scopes[scope][m]["point"] for m in ("macro_f1", "micro_f1")}
                            for scope in ("test | Rule A", "shift | Rule C") if scope in scopes}
    repeat = config.EVAL_DIR / f"llm_repeat_{name}.json"
    info["repeat_agreement"] = (json.loads(repeat.read_text())["all_runs_exact_agreement"]
                                if repeat.exists() else "not measured")
    if name == DEEPSEEK:
        info["caveat"] = CONTAMINATION
    return info


def _oov(state: dict):
    """Vectorizer and reference rates for the per-document statistic, or the reason it is unavailable."""
    try:
        from src.baseline import load_frozen_pipeline, model_version
        from src.service_reference import load_reference
        return load_frozen_pipeline().named_steps["tfidf"], load_reference(model_version())
    except (SystemExit, Exception) as e:
        state["oov_unavailable"] = f"{type(e).__name__}: {e}"
        return None


@dataclass
class Trace:
    endpoint: str
    model: str
    point: str
    text: str | None = None
    raw: bytes | None = None
    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    received_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    started: float = field(default_factory=time.perf_counter)
    mode: str = "local"
    served_model: str | None = None
    fallback_reason: str | None = None
    oov: tuple[float, float] | None = None
    runs: list[ModelRun] = field(default_factory=list)
    shadow: tuple | None = None


def outcome_run(role: str, out: Outcome) -> ModelRun:
    if out.records is None:
        return ModelRun(role, out.model_name, out.model_version, out.operating_point, out.status, out.error,
                        out.latency_ms)
    return run_from_records(role, out.model_name, out.model_version, out.operating_point, out.records,
                            out.latency_ms, out.scored.cost_usd, out.status, out.error)


def _load_llm(mode: str, plog, llm_loader):
    if mode == "local":
        return None, None
    if mode == "shadow" and not plog.enabled:
        return None, "shadow mode needs DATABASE_URL: shadow predictions are only logged"
    try:
        predictor = llm_loader()
    except (SystemExit, Exception) as e:
        return None, f"{type(e).__name__}: {e}"
    return LLMRunner(predictor, config.SERVICE_LLM_TIMEOUT_S, config.SERVICE_LLM_CONCURRENCY), None


def create_app(loader=load_predictors, models=None, mode=None, llm_loader=None, log_factory=open_log,
               search_client=None, search_env=None) -> FastAPI:
    state: dict = {}
    mode = mode or config.SERVICE_MODE
    llm_loader = llm_loader or (lambda: llm_predictor(config.SERVICE_LLM_MODEL))
    search_env = os.environ if search_env is None else search_env
    search_cfg = search.settings(search_env)

    @asynccontextmanager
    async def lifespan(app):
        state["predictors"], state["failed"] = loader(models or config.SERVICE_MODELS)
        if config.SERVICE_REQUIRE_ALL_MODELS and state["failed"]:
            raise RuntimeError(f"models failed to load: {state['failed']}")
        state["log"] = log_factory()
        state["llm"], state["llm_unavailable"] = _load_llm(mode, state["log"], llm_loader)
        if state["llm_unavailable"]:
            if mode == "llm" and config.SERVICE_REQUIRE_ALL_MODELS:
                raise RuntimeError(f"LLM failed to load: {state['llm_unavailable']}")
            log.warning("%s mode without the LLM: %s", mode, state["llm_unavailable"])
        state["oov"] = _oov(state)
        state["search"] = search_client or search.client_from_env(search_env)
        yield
        if state["llm"] is not None:
            state["llm"].close()
        state["log"].close()

    def mode_info() -> dict:
        llm = state.get("llm")
        return {"mode": mode, "applies_to": config.SERVICE_PRIMARY_MODEL,
                "llm_model": llm.predictor.name if llm else config.SERVICE_LLM_MODEL,
                "llm_version": llm.predictor.version if llm else None,
                "llm_timeout_s": config.SERVICE_LLM_TIMEOUT_S,
                "llm_unavailable": state.get("llm_unavailable"),
                "data": llm.predictor.notes.get("data") if llm else None}

    @contextmanager
    def tracked(trace: Trace):
        status, error = 200, None
        try:
            yield trace
        except HTTPException as e:
            status, error = e.status_code, str(e.detail)
            raise
        except Exception as e:
            status, error = 500, f"{type(e).__name__}: {e}"
            raise
        finally:
            finish(trace, status, error)

    def finish(trace: Trace, status: int, error: str | None) -> None:
        plog = state["log"]
        if not plog.enabled:
            return
        text = trace.text
        req = RequestLog(
            trace.request_id, trace.received_at, trace.endpoint, trace.mode, trace.model, trace.point,
            "pdf" if trace.raw is not None else "text",
            digest(text if text is not None else (trace.raw or b"")), None if text is None else len(text),
            None if trace.raw is None else len(trace.raw), text, status,
            1000 * (time.perf_counter() - trace.started), error, trace.served_model, trace.fallback_reason,
            *(trace.oov or (None, None)), runs=trace.runs)
        plog.submit_request(req)
        if trace.shadow is not None and status == 200:
            rid = trace.request_id
            state["llm"].shadow(*trace.shadow, lambda out: plog.submit_run(rid, outcome_run("shadow", out)))

    app = FastAPI(title="CUAD clause review", lifespan=lifespan)
    if config.SERVICE_CORS_ORIGINS:
        app.add_middleware(CORSMiddleware, allow_origins=list(config.SERVICE_CORS_ORIGINS),
                           allow_methods=["GET", "POST"], allow_headers=["Content-Type"], allow_credentials=False)

    def new_trace(endpoint: str, model: str, point: str) -> Trace:
        return Trace(endpoint, model, point, mode=mode if model == config.SERVICE_PRIMARY_MODEL else "local")

    def classify(text: str, model: str, point: str, extraction, trace: Trace) -> dict:
        trace.text = text
        predictor = state["predictors"].get(model)
        if predictor is None:
            reason = state["failed"].get(model, "not served")
            raise HTTPException(400, f"model {model!r} unavailable: {reason}")
        if point not in POINTS:
            raise HTTPException(400, f"unknown operating point {point!r}")
        if point not in predictor.thresholds:
            raise HTTPException(400, f"{point} unavailable for {model}: {predictor.notes.get(point, '')}")
        if len(text) > config.SERVICE_MAX_TEXT_CHARS:
            raise HTTPException(413, f"text over {config.SERVICE_MAX_TEXT_CHARS:,} characters")
        segs = segment_text(text)
        if not segs:
            raise HTTPException(422, "no text to classify")
        llm, served, fallback = state.get("llm"), None, None
        if trace.mode == "llm":
            attempt = (llm.call(segs, point) if llm is not None else
                       Outcome(config.SERVICE_LLM_MODEL, None, point, "error", state["llm_unavailable"]))
            if attempt.ok:
                served = attempt
            else:
                trace.runs.append(outcome_run("llm_attempt", attempt))
                fallback = {"from": attempt.model_name, "status": attempt.status, "reason": attempt.error}
                trace.fallback_reason = f"{attempt.status}: {attempt.error}"
        if served is None:
            try:
                scored, recs, ms = score_document(predictor, segs, point)
            except ServiceBudget as e:
                raise HTTPException(402, f"spend cap: {e}") from e
            except ServiceUpstream as e:
                raise HTTPException(502, f"every model call failed: {e}") from e
            served = Outcome(predictor.name, predictor.version, point, "ok", None, scored, recs, ms)
        else:
            predictor = llm.predictor
        scored, recs = served.scored, served.records
        trace.served_model = predictor.name
        trace.runs.append(outcome_run("served", served))
        if trace.mode == "shadow" and llm is not None:
            trace.shadow = (segs, point)
        note = " ".join(filter(None, (POINTS[point], predictor.notes.get(point))))
        out = {"model": predictor.name, "model_version": predictor.version, "operating_point": point,
               "operating_point_note": note, "notices": list(NOTICES),
               "segments_total": len(recs), "segments_flagged": sum(bool(r["labels"]) for r in recs),
               "segments_not_classified": sum(not r["scored"] for r in recs), "cost_usd": scored.cost_usd,
               "segments": recs}
        if trace.mode != "local":
            out["requested_model"], out["service_mode"] = model, trace.mode
        if fallback is not None:
            out["fallback"] = fallback
        if state.get("oov") is not None:
            vectorizer, rates = state["oov"]
            rate = oov_rate([s.text for s in segs], vectorizer)
            pct = float(percentileofscore(rates, rate))
            trace.oov = (rate, pct)
            out["input_check"] = {"oov_rate": rate, "validation_percentile": pct,
                                  "note": "descriptive: the calibrated drift monitor (Step 5) works on "
                                          "batches of 5 contracts, not single documents"}
        if extraction is not None:
            out["extraction"] = {"pages": extraction.pages, "ocr_pages": extraction.ocr_pages,
                                 "warnings": extraction.warnings, "text": extraction.text,
                                 "page_starts": extraction.page_starts}
        return out

    async def read_pdf(file: UploadFile, trace: Trace):
        data = await file.read()
        trace.raw = data
        if len(data) > config.SERVICE_MAX_UPLOAD_MB * 1e6:
            raise HTTPException(413, f"file over {config.SERVICE_MAX_UPLOAD_MB:g} MB")
        try:
            return extract(data)
        except PdfError as e:
            raise HTTPException(400, str(e)) from e

    @app.get("/health")
    def health():
        return {"status": "ok", "models": sorted(state["predictors"]), "serving": mode_info(),
                "prediction_log": state["log"].stats()}

    @app.get("/models")
    def models_info():
        return {"served": {n: _model_info(n, p) for n, p in state["predictors"].items()},
                "unavailable": state["failed"], "operating_points": POINTS, "notices": list(NOTICES),
                "serving": mode_info(),
                "limits": {"max_upload_mb": config.SERVICE_MAX_UPLOAD_MB, "max_text_chars": config.SERVICE_MAX_TEXT_CHARS}}

    def search_client_or_503():
        if state.get("search") is None:
            raise HTTPException(503, "search is off: SEARCH_URL is unset")
        return state["search"]

    def run_search(**params) -> dict:
        client = search_client_or_503()
        try:
            return search.search(client, search_cfg["index"], **params)
        except (ApiError, TransportError) as e:
            raise HTTPException(503, f"search unavailable: {type(e).__name__}") from e

    @app.post("/classify")
    def classify_text(req: ClassifyRequest):
        with tracked(new_trace("classify", req.model, req.operating_point)) as trace:
            if req.index and not search_cfg["index_reviews"]:
                raise HTTPException(403, "indexing reviewed contracts is off: SEARCH_INDEX_REVIEWS is not 1")
            if req.index:
                search_client_or_503()
            out = classify(req.text, req.model, req.operating_point, None, trace)
            if req.index:
                try:
                    search.ensure_index(state["search"], search_cfg["index"])
                    n = search.index_docs(state["search"], search_cfg["index"],
                                          search.review_docs(req.text, out, req.title, req.contract_type))
                except (ApiError, TransportError, RuntimeError) as e:
                    raise HTTPException(503, f"search indexing failed: {type(e).__name__}") from e
                out["search_index"] = {"contract_id": search.review_contract_id(req.text), "segments": n}
            return out

    @app.get("/search")
    def search_contracts(q: str = "", label: list[str] = Query(default=[]),
                         contract_type: list[str] = Query(default=[]), source: list[str] = Query(default=[]),
                         model: list[str] = Query(default=[]), split: list[str] = Query(default=[]),
                         page: int = Query(1, ge=1), size: int = Query(10, ge=1, le=search.MAX_PAGE_SIZE)):
        return run_search(q=q, labels=label, contract_types=contract_type, sources=source, models=model,
                          splits=split, page=page, size=size)

    @app.get("/search/status")
    def search_status():
        client = state.get("search")
        if client is None:
            return {"enabled": False, "reason": "SEARCH_URL is unset"}
        try:
            count = client.count(index=search_cfg["index"])["count"]
        except Exception as e:
            return {"enabled": True, "reachable": False, "index": search_cfg["index"], "error": type(e).__name__}
        return {"enabled": True, "reachable": True, "index": search_cfg["index"], "segments": count,
                "index_reviews": search_cfg["index_reviews"]}

    @app.get("/search/page", response_class=HTMLResponse)
    def search_page(q: str = "", label: str = ""):
        result = error = None
        if q or label:
            try:
                result = run_search(q=q, labels=[label] if label else [])
            except HTTPException as e:
                error = f"{e.status_code}: {e.detail}"
        return _search_page(q, label, result, error)

    @app.post("/classify/pdf")
    async def classify_pdf(file: UploadFile = File(...), model: str = Form(...),
                           operating_point: str = Form("balanced")):
        with tracked(new_trace("classify_pdf", model, operating_point)) as trace:
            ex = await read_pdf(file, trace)
            return await run_in_threadpool(classify, ex.text, model, operating_point, ex, trace)

    @app.get("/", response_class=HTMLResponse)
    def page():
        return _page(state)

    @app.post("/review", response_class=HTMLResponse)
    async def review(text: str = Form(""), model: str = Form(...), operating_point: str = Form("balanced"),
                     file: UploadFile | None = File(None)):
        try:
            with tracked(new_trace("review", model, operating_point)) as trace:
                if file is not None and file.filename:
                    ex = await read_pdf(file, trace)
                    text = ex.text
                    result = await run_in_threadpool(classify, ex.text, model, operating_point, ex, trace)
                else:
                    result = await run_in_threadpool(classify, text, model, operating_point, None, trace)
        except HTTPException as e:
            return HTMLResponse(_page(state, error=f"{e.status_code}: {e.detail}"), status_code=e.status_code)
        return _page(state, text, result)

    return app


def _search_page(q: str, label: str, result: dict | None, error: str | None) -> str:
    e = html.escape
    parts = ["<!doctype html><html><head><meta charset='utf-8'><title>Contract search</title><style>"
             "body{font-family:system-ui,sans-serif;max-width:60rem;margin:1rem auto;padding:0 1rem}"
             "mark{background:#ffe08a}.hit{border-left:4px solid #06c;padding:.3rem .6rem;margin:.4rem 0}"
             ".labels{font-size:.85rem;font-weight:600;color:#034}</style></head><body><h1>Contract search</h1>",
             '<form method="get" action="/search/page">'
             f'<input name="q" value="{e(q)}" placeholder="Words or &quot;a phrase&quot;" size="40"> '
             f'<input name="label" value="{e(label)}" placeholder="Clause type, e.g. Uncapped Liability" '
             'size="32"> <button type="submit">Search</button></form>']
    if error:
        parts.append(f"<p>{e(error)}</p>")
    if result is not None:
        parts.append("<p>" + " ".join(e(n) for n in result["notices"]) + "</p>"
                     f"<p>{result['total_contracts']} contracts, {result['total_segments']} matching segments.</p>")
        for r in result["results"]:
            parts.append(f"<h3>{e(r['title'] or r['contract_id'])}</h3>"
                         f"<p>{e(r['contract_type'])}, {e(r['source'])}</p>")
            for m in r["matches"]:
                parts.append(f'<div class="hit"><div class="labels">{e(", ".join(m["labels"]) or "no clause flagged")}'
                             "</div>" + " ... ".join(m["highlights"]) + "</div>")
    parts.append("</body></html>")
    return "".join(parts)


def _page(state: dict, text: str | None = None, result: dict | None = None, error: str | None = None) -> str:
    e = html.escape
    options = "".join(f'<option value="{e(n)}">{e(n)}</option>' for n in sorted(state["predictors"]))
    points = "".join(f'<option value="{e(p)}">{e(p)}</option>' for p in POINTS)
    parts = ["<!doctype html><html><head><meta charset='utf-8'><title>Clause review</title><style>"
             "body{font-family:system-ui,sans-serif;max-width:60rem;margin:1rem auto;padding:0 1rem}"
             ".notice{background:#fff4d6;padding:.5rem 1rem;border-left:4px solid #c90}"
             ".flag{background:#dff0ff;border-left:4px solid #06c;display:block;margin:.4rem 0;padding:.3rem}"
             ".unscored{background:#fde2e2;border-left:4px solid #c00;display:block;margin:.4rem 0;padding:.3rem}"
             ".labels{font-size:.85rem;font-weight:600;color:#034}"
             "pre{white-space:pre-wrap;font-family:inherit}</style></head><body>",
             "<h1>Contract clause review</h1>",
             '<div class="notice">' + "<br>".join(e(n) for n in NOTICES) + "</div>",
             '<form method="post" action="/review" enctype="multipart/form-data">'
             '<p><textarea name="text" rows="8" cols="90" placeholder="Paste contract text"></textarea></p>'
             '<p>or PDF: <input type="file" name="file" accept="application/pdf"></p>'
             f'<p>Model <select name="model">{options}</select> '
             f'Operating point <select name="operating_point">{points}</select> '
             '<button type="submit">Review</button></p></form>']
    if state["failed"]:
        parts.append("<p>Unavailable models: " + "; ".join(f"{e(k)} ({e(v)})" for k, v in state["failed"].items())
                     + "</p>")
    if DEEPSEEK in state["predictors"]:
        parts.append(f"<p>{e(DEEPSEEK)} sends the document text to Fireworks.</p>")
    llm = state.get("llm")
    if llm is not None:
        parts.append(f"<p>Reviews with {e(config.SERVICE_PRIMARY_MODEL)} also run {e(llm.predictor.name)}: "
                     f"{e(llm.predictor.notes.get('data', 'document text is sent to its provider'))}.</p>")
    if error:
        parts.append(f'<p class="notice">{e(error)}</p>')
    if result is not None and text is not None:
        parts.append(f"<h2>{e(result['model'])}, {e(result['operating_point'])}</h2>"
                     f"<p>{e(result['operating_point_note'])}</p>"
                     f"<p>{result['segments_flagged']} of {result['segments_total']} segments flagged; "
                     f"{result['segments_not_classified']} not classified.</p>")
        if "input_check" in result:
            ic = result["input_check"]
            parts.append(f"<p>Out-of-vocabulary rate {ic['oov_rate']:.4f}, at the "
                         f"{ic['validation_percentile']:.0f}th percentile of validation contracts "
                         f"({e(ic['note'])}).</p>")
        if "extraction" in result:
            ex = result["extraction"]
            parts.append(f"<p>PDF: {ex['pages']} pages, OCR on {len(ex['ocr_pages'])}. "
                         + " ".join(e(w) for w in ex["warnings"]) + "</p>")
        parts.append("<pre>")
        pos = 0
        for r in result["segments"]:
            parts.append(e(text[pos:r["start"]]))
            body = e(text[r["start"]:r["end"]])
            if not r["scored"]:
                parts.append(f'<span class="unscored"><span class="labels">not classified</span>\n{body}</span>')
            elif r["labels"]:
                tags = ", ".join(f"{e(l['label'])} {l['confidence']:.2f}" for l in r["labels"])
                parts.append(f'<span class="flag"><span class="labels">{tags}</span>\n{body}</span>')
            else:
                parts.append(body)
            pos = r["end"]
        parts.append(e(text[pos:]) + "</pre>")
    parts.append("</body></html>")
    return "".join(parts)


app = create_app()
