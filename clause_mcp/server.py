from __future__ import annotations

import difflib
import json
import sys
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack, asynccontextmanager, redirect_stdout
from functools import cache
from typing import Annotated, Literal

import httpx
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations
from pydantic import Field

from src import config

Connect = Callable[[], AbstractAsyncContextManager[httpx.AsyncClient]]

INSTRUCTIONS = (
    "Clause Review flags 33 CUAD clause types (such as Anti-Assignment, Change Of Control and Governing Law) "
    "in commercial contract text. Every flag is a suggestion for a lawyer to check, not a decision, and "
    "unflagged text is not cleared. Segments reported as not classified were not scored and must be read. "
    "The first call after a quiet spell can take about a minute while the service starts."
)
OFFLINE = ToolAnnotations(read_only_hint=True, open_world_hint=False)
SERVICE = ToolAnnotations(read_only_hint=True, open_world_hint=True)


@cache
def clause_definitions() -> dict:
    return json.loads(config.CLAUSE_DEFINITIONS.read_text())


def remote(url: str = config.MCP_SERVICE_URL, transport: httpx.AsyncBaseTransport | None = None) -> Connect:
    @asynccontextmanager
    async def connect():
        async with httpx.AsyncClient(base_url=url, transport=transport, timeout=config.MCP_TIMEOUT_S) as client:
            yield client
    return connect


def local(app=None) -> Connect:
    @asynccontextmanager
    async def connect():
        async with AsyncExitStack() as stack:
            with redirect_stdout(sys.stderr):
                served = app or _service_app()
                await stack.enter_async_context(served.router.lifespan_context(served))
            transport = httpx.ASGITransport(app=served)
            yield await stack.enter_async_context(
                httpx.AsyncClient(transport=transport, base_url="http://local", timeout=None))
    return connect


def _service_app():
    from service.app import create_app
    return create_app()


def _detail(response: httpx.Response) -> str:
    try:
        return str(response.json().get("detail", response.text))
    except ValueError:
        return response.text[:500]


async def _call(client: httpx.AsyncClient, method: str, path: str, **kwargs) -> dict:
    try:
        response = await client.request(method, path, **kwargs)
    except httpx.TimeoutException as e:
        raise ToolError(f"The review service at {client.base_url} did not answer within "
                        f"{config.MCP_TIMEOUT_S:.0f} s; it may still be starting. Try again.") from e
    except httpx.HTTPError as e:
        raise ToolError(f"Could not reach the review service at {client.base_url}: {type(e).__name__}: {e}") from e
    if response.status_code >= 400:
        raise ToolError(f"The review service refused the request ({response.status_code}): {_detail(response)}")
    return response.json()


def _meaning(label: str) -> str:
    return clause_definitions()["definitions"].get(label, "")


def _resolve(label: str) -> str:
    order = clause_definitions()["label_order"]
    by_key = {lab.casefold(): lab for lab in order}
    found = by_key.get(" ".join(label.split()).casefold())
    if found:
        return found
    close = difflib.get_close_matches(label.casefold(), list(by_key), n=3, cutoff=0.5)
    hint = f" Closest: {', '.join(by_key[c] for c in close)}." if close else ""
    raise ToolError(f"Unknown clause type {label!r}.{hint} Call list_clause_types for all 33.")


def summarize(result: dict, text: str) -> dict:
    flagged, unscored = [], []
    for seg in result["segments"]:
        span = {"segment_id": seg["segment_id"], "start": seg["start"], "end": seg["end"],
                "text": text[seg["start"]:seg["end"]]}
        if not seg["scored"]:
            unscored.append(span)
        elif seg["labels"]:
            flagged.append({**span, "labels": [{"label": lab["label"], "score": lab["confidence"],
                                                "meaning": _meaning(lab["label"])} for lab in seg["labels"]]})
    out = {key: result[key] for key in ("model", "model_version", "operating_point", "operating_point_note",
                                        "notices", "segments_total", "segments_flagged",
                                        "segments_not_classified", "cost_usd")}
    out["flagged"] = flagged
    out["not_classified"] = unscored
    if "input_check" in result:
        out["input_check"] = result["input_check"]
    return out


def create_server(connect: Connect | None = None) -> MCPServer:
    connect = connect or remote()
    state: dict = {}

    @asynccontextmanager
    async def lifespan(_server):
        async with connect() as client:
            state["client"] = client
            yield

    server = MCPServer("clause-review", instructions=INSTRUCTIONS, lifespan=lifespan)

    @server.tool(title="Review a contract", annotations=SERVICE)
    async def review_contract(
        text: Annotated[str, Field(description="Contract text, plain. Up to 1,000,000 characters.")],
        model: Annotated[str, Field(description="Model to run; list_models gives the served ones. "
                                                "transformer-tuned is the fine-tuned legal-BERT; baseline is TF-IDF.")]
        = config.MCP_DEFAULT_MODEL,
        operating_point: Annotated[Literal["balanced", "high_recall"], Field(
            description="balanced: thresholds tuned on validation for F1. high_recall: lower thresholds that "
                        "flag more clauses at a large precision cost.")] = "balanced",
    ) -> dict:
        """Split a contract into segments and flag the CUAD clause types each segment may contain.

        Returns the flagged segments with their character span (start, end) in the text you sent, the segment
        text, and each flagged label with its model score (0 to 1) and plain-English meaning. Segments in
        not_classified were not scored and must be read by a person. Every flag is a suggestion for a lawyer
        to check; unflagged text is not cleared."""
        result = await _call(state["client"], "POST", "/classify",
                             json={"text": text, "model": model, "operating_point": operating_point})
        return summarize(result, text)

    @server.tool(title="List clause types", annotations=OFFLINE)
    def list_clause_types() -> dict:
        """List the 33 CUAD clause types the classifier can flag, each with its plain-English meaning."""
        defs = clause_definitions()
        return {"source": defs["source"],
                "clause_types": [{"label": lab, "meaning": defs["definitions"][lab]} for lab in defs["label_order"]]}

    @server.tool(title="Explain a clause type", annotations=OFFLINE)
    def explain_label(
        label: Annotated[str, Field(description="A clause type name, such as 'Change Of Control'.")],
    ) -> dict:
        """Explain what a CUAD clause type label means, in the words of CUAD's own category description."""
        found = _resolve(label)
        return {"label": found, "meaning": _meaning(found), "source": clause_definitions()["source"]}

    @server.tool(title="List models", annotations=SERVICE)
    async def list_models() -> dict:
        """List the models the review service serves, their versions, operating points, held-out macro and
        micro F1 on the CUAD test and distribution-shift sets, and the service limits."""
        return await _call(state["client"], "GET", "/models")

    return server
