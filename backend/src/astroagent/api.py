from __future__ import annotations

import json
import pathlib
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from pydantic import BaseModel

from .graph import build_graph

_CHECKPOINT_DB = pathlib.Path(__file__).parent.parent.parent.parent / "checkpoints.db"

_graph = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _graph
    async with AsyncSqliteSaver.from_conn_string(str(_CHECKPOINT_DB)) as checkpointer:
        _graph = build_graph(checkpointer)
        yield


app = FastAPI(title="AstroAgent API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Global exception handlers ─────────────────────────────────────────

@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    first = exc.errors()[0] if exc.errors() else {}
    field = str(first.get("loc", ["?"])[-1])
    msg = first.get("msg", str(exc))
    return JSONResponse(status_code=422, content={"error": f"Invalid field '{field}': {msg}"})


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=500, content={"error": f"Internal server error: {exc}"})


# ── Models ────────────────────────────────────────────────────────────

class BirthDetails(BaseModel):
    date: str
    time: Optional[str] = None
    place: str


class ChatRequest(BaseModel):
    message: str
    session_id: str
    birth_details: Optional[BirthDetails] = None


# ── Routes ────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/chat")
async def chat(body: ChatRequest):
    async def generate() -> AsyncGenerator[str, None]:
        config = {"configurable": {"thread_id": body.session_id}}

        # Check if this session already has a checkpoint so we know whether to
        # initialize all channels (first call) or just append the new message.
        existing = await _graph.aget_state(config)
        is_new_session = not existing or not existing.values

        if existing and existing.values:
            existing_chart = existing.values.get("chart_data") or {}
            print(
                f"[/chat] existing chart_data in checkpoint: "
                f"{list(existing_chart.keys()) if isinstance(existing_chart, dict) else type(existing_chart).__name__}"
            )

        input_state: dict = {"messages": [HumanMessage(content=body.message)]}

        if is_new_session:
            # Initialise every channel so MemorySaver tracks them from the start.
            # Without this, LangGraph 1.2.x silently drops updates to keys that
            # were never present in the first checkpoint.
            input_state.update({
                "birth_details": {},
                "chart_data": {},
                "intent": "",
                "tool_outputs": [],
                "error": None,
            })

        if body.birth_details:
            # Explicit birth details: update birth_details and reset chart_data
            # so chart_node recomputes rather than reusing a stale chart.
            details = body.birth_details.model_dump()
            if not details.get("time"):
                details["time"] = "12:00"
                details["time_was_defaulted"] = True
            input_state["birth_details"] = details
            input_state["chart_data"] = {}

        print(f"[/chat] session={body.session_id!r} is_new={is_new_session} "
              f"input_keys={list(input_state.keys())}")

        try:
            async for event in _graph.astream_events(input_state, config, version="v2"):
                kind: str = event["event"]

                if kind == "on_chat_model_stream":
                    node = event.get("metadata", {}).get("langgraph_node", "")
                    if node not in {"chart_node", "horoscope_node", "general_node", "off_topic_node", "crisis_node"}:
                        continue
                    chunk = event["data"]["chunk"]
                    content = chunk.content
                    if isinstance(content, str) and content:
                        yield f'data: {json.dumps({"type": "token", "content": content})}\n\n'
                    elif isinstance(content, list):
                        for block in content:
                            if isinstance(block, dict) and block.get("type") == "text":
                                text = block.get("text", "")
                                if text:
                                    yield f'data: {json.dumps({"type": "token", "content": text})}\n\n'

                elif kind == "on_tool_start":
                    payload = {
                        "type": "tool_call",
                        "name": event.get("name", ""),
                        "input": event["data"].get("input", {}),
                    }
                    yield f"data: {json.dumps(payload)}\n\n"

                elif kind == "on_tool_end":
                    output = event["data"].get("output", "")
                    payload = {
                        "type": "tool_result",
                        "name": event.get("name", ""),
                        "content": str(output),
                    }
                    yield f"data: {json.dumps(payload)}\n\n"

                elif kind == "on_chat_model_end":
                    node = event.get("metadata", {}).get("langgraph_node", "")
                    if node in {"chart_node", "horoscope_node", "general_node",
                                "off_topic_node", "crisis_node"}:
                        output = event.get("data", {}).get("output")
                        if output is not None:
                            usage = getattr(output, "usage_metadata", None)
                            if isinstance(usage, dict) and usage:
                                yield f'data: {json.dumps({"type": "usage", "input_tokens": usage.get("input_tokens", 0), "output_tokens": usage.get("output_tokens", 0)})}\n\n'

        except Exception as exc:
            # Always surface errors as an SSE event so the client knows what happened
            yield f'data: {json.dumps({"type": "error", "content": str(exc)})}\n\n'

        # "done" is unconditional — the stream never hangs silently
        yield f'data: {json.dumps({"type": "done"})}\n\n'

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/chart/{session_id}")
async def get_chart(session_id: str):
    config = {"configurable": {"thread_id": session_id}}
    snapshot = await _graph.aget_state(config)
    has_values = snapshot is not None and bool(snapshot.values)
    print(f"[/chart/{session_id}] snapshot.values keys: {list(snapshot.values.keys()) if has_values else 'NONE'}")
    if not has_values:
        raise HTTPException(status_code=404, detail="Session not found")
    chart_data = snapshot.values.get("chart_data") or {}
    print(f"[/chart/{session_id}] chart_data keys: {list(chart_data.keys()) if chart_data else 'EMPTY'}")
    if not chart_data:
        raise HTTPException(status_code=404, detail="Chart not yet computed for this session")
    return chart_data


@app.get("/debug/{session_id}")
async def debug_session(session_id: str):
    config = {"configurable": {"thread_id": session_id}}
    snapshot = await _graph.aget_state(config)
    if snapshot is None or not snapshot.values:
        raise HTTPException(status_code=404, detail="Session not found")
    return {
        "values": {
            k: str(v) if not isinstance(v, (dict, list, str, int, float, bool, type(None))) else v
            for k, v in snapshot.values.items()
        },
        "next": list(snapshot.next),
        "config": snapshot.config,
    }
