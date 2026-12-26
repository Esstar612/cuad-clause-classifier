import asyncio
import json

import httpx
import pytest

pytest.importorskip("mcp")
from mcp import Client

from clause_mcp.__main__ import parse_args
from clause_mcp.server import clause_definitions, create_server, local, remote
from src import config
from tests.test_service import TEXT, _app

SEGMENTS = [{"segment_id": "doc_0", "start": 0, "end": 11, "scored": True,
             "labels": [{"label": "Governing Law", "confidence": 0.912345}]},
            {"segment_id": "doc_1", "start": 13, "end": 24, "scored": True, "labels": []},
            {"segment_id": "doc_2", "start": 26, "end": 37, "scored": False, "labels": []}]
CONTRACT = "Laws of NY.\n\nPlain text.\n\nUnscored...."
RESULT = {"model": "transformer-tuned", "model_version": "v1", "operating_point": "balanced",
          "operating_point_note": "Rule B", "notices": ["Every flag is a suggestion."], "segments_total": 3,
          "segments_flagged": 1, "segments_not_classified": 1, "cost_usd": 0.0, "segments": SEGMENTS}


def _run(server, calls):
    async def go():
        async with Client(server) as client:
            return [await client.call_tool(name, args) for name, args in calls]
    return asyncio.run(go())


def _mocked(handler):
    requests = []

    def record(request):
        requests.append(request)
        return handler(request)
    return create_server(remote("http://svc", httpx.MockTransport(record))), requests


def _json(result):
    return json.loads(result.content[0].text)


def test_lists_tools_in_process():
    async def go():
        async with Client(create_server(remote("http://svc", httpx.MockTransport(lambda r: httpx.Response(500))))) as c:
            return (await c.list_tools()).tools
    tools = {t.name: t for t in asyncio.run(go())}
    assert set(tools) == {"review_contract", "list_clause_types", "explain_label", "list_models"}
    schema = tools["review_contract"].input_schema
    assert schema["required"] == ["text"]
    assert schema["properties"]["operating_point"]["enum"] == ["balanced", "high_recall"]
    assert schema["properties"]["model"]["default"] == config.MCP_DEFAULT_MODEL
    assert all(t.annotations.read_only_hint for t in tools.values())


def test_review_contract_returns_flags_spans_and_meanings():
    server, requests = _mocked(lambda r: httpx.Response(200, json=RESULT))
    [result] = _run(server, [("review_contract", {"text": CONTRACT, "operating_point": "high_recall"})])
    assert not result.is_error
    assert json.loads(requests[0].content) == {"text": CONTRACT, "model": config.MCP_DEFAULT_MODEL,
                                               "operating_point": "high_recall"}
    assert requests[0].url == "http://svc/classify"
    out = _json(result)
    assert out["segments_flagged"] == 1 and out["notices"] == ["Every flag is a suggestion."]
    [flag] = out["flagged"]
    assert (flag["start"], flag["end"], flag["text"]) == (0, 11, "Laws of NY.")
    assert flag["labels"] == [{"label": "Governing Law", "score": 0.912345,
                               "meaning": clause_definitions()["definitions"]["Governing Law"]}]
    assert out["not_classified"] == [{"segment_id": "doc_2", "start": 26, "end": 37, "text": "Unscored..."}]


def test_service_errors_reach_the_model():
    server, _ = _mocked(lambda r: httpx.Response(400, json={"detail": "model 'nope' unavailable: not served"}))
    [result] = _run(server, [("review_contract", {"text": "x", "model": "nope"})])
    assert result.is_error and "(400): model 'nope' unavailable" in result.content[0].text


def test_timeout_says_the_service_may_be_starting():
    def slow(request):
        raise httpx.ReadTimeout("timed out", request=request)
    server, _ = _mocked(slow)
    [result] = _run(server, [("list_models", {})])
    assert result.is_error and "may still be starting" in result.content[0].text


def test_list_models_passes_service_info_through():
    info = {"served": {"baseline": {"version": "b1"}}, "unavailable": {}}
    server, requests = _mocked(lambda r: httpx.Response(200, json=info))
    [result] = _run(server, [("list_models", {})])
    assert _json(result) == info and requests[0].url == "http://svc/models"


def test_clause_types_and_labels_need_no_service():
    server, requests = _mocked(lambda r: httpx.Response(500))
    types, exact, loose, unknown = _run(server, [("list_clause_types", {}), ("explain_label", {"label": "Anti-Assignment"}),
                                                 ("explain_label", {"label": "  change of   CONTROL "}),
                                                 ("explain_label", {"label": "chnage of control"})])
    defs = clause_definitions()
    assert [t["label"] for t in _json(types)["clause_types"]] == defs["label_order"] and len(defs["label_order"]) == 33
    assert _json(exact)["meaning"] == defs["definitions"]["Anti-Assignment"]
    assert _json(loose)["label"] == "Change Of Control"
    assert unknown.is_error and "Closest: Change Of Control" in unknown.content[0].text
    assert requests == []


def test_local_mode_runs_the_service_in_process(monkeypatch, tmp_path):
    server = create_server(local(_app(monkeypatch, tmp_path)))
    models, review = _run(server, [("list_models", {}), ("review_contract", {"text": TEXT, "model": "stub"})])
    assert "stub" in _json(models)["served"]
    out = _json(review)
    assert out["flagged"][0]["labels"][0]["label"] == "Governing Law"
    assert out["flagged"][0]["text"].startswith("This Agreement is governed")
    assert len(out["not_classified"]) == 1


def test_cli_defaults_and_env(monkeypatch):
    args = parse_args([])
    assert (args.local, args.transport, args.url) == (False, "stdio", config.MCP_SERVICE_URL)
    monkeypatch.setenv("CLAUSE_REVIEW_LOCAL", "1")
    assert parse_args([]).local
    assert parse_args(["--transport", "streamable-http", "--port", "9000"]).port == 9000
