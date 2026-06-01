import json
import logging
import re
import time
from typing import Optional
from uuid import UUID

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Query, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.ai.attack_chains import detect_chains
from app.ai.commentary import get_commentary
from app.ai.custom_agent_client import analyze_scan, chat
from app.ai.model_client import is_available as model_is_available
from app.ai.research_client import tor_status
from app.ai.web_search import search_vulnerability, search_dark_web
from app.config import settings
from app.database import AsyncSessionLocal, init_db
from app.metrics import active_scans, metrics_endpoint, scans_total
from app.models.finding import Finding
from app.models.scan import Scan
from app.schemas.finding import FindingOut, ReportOut
from app.schemas.agent import (
    AgentActionCreate,
    AgentActionOut,
    AgentDashboardOut,
    AgentJobOut,
    AgentMessageIn,
    AgentMessageOut,
    AgentSessionCreate,
    AgentSessionOut,
    ScopePolicyIn,
    ScopePolicyOut,
)
from app.schemas.scan import ScanRequest, ScanResponse, ScanStatusResponse
from app.services.agent_service import (
    approve_action,
    create_session,
    get_dashboard,
    get_job,
    handle_message,
    list_actions,
    propose_manual_action,
    reject_action,
    save_scope,
)
from app.services.agent_terminal import bridge_terminal
from app.services.scan_service import run_scan
from app.services.websocket_service import manager

app = FastAPI(
    title="NEXUS API",
    description="AI-Powered Network & Web Vulnerability Scanner",
    version="5.0"
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger("nexus.api")
_rate_limits: dict[str, dict[str, float | int]] = {}

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def production_guardrails(request: Request, call_next):
    started = time.perf_counter()
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    window = _rate_limits.get(client_ip)

    if not window or now >= float(window["reset"]):
        window = {"count": 0, "reset": now + 60}
        _rate_limits[client_ip] = window

    window["count"] = int(window["count"]) + 1
    if int(window["count"]) > settings.rate_limit_rpm:
        response = JSONResponse(
            status_code=429,
            content={"detail": "Rate limit exceeded. Try again shortly."},
        )
    else:
        try:
            response = await call_next(request)
        except Exception:
            duration = (time.perf_counter() - started) * 1000
            logger.exception("%s | %s | %s | 500 | %.2fms", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), request.method, request.url.path, duration)
            raise

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    duration = (time.perf_counter() - started) * 1000
    status = response.status_code
    log_fn = logger.info
    if status >= 500:
        log_fn = logger.error
    elif status >= 400:
        log_fn = logger.warning
    log_fn("%s | %s | %s | %s | %.2fms", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), request.method, request.url.path, status, duration)
    return response


class AIChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    scan_id: Optional[UUID] = None


class AIChatResponse(BaseModel):
    response: str
    sources: list = Field(default_factory=list)


class AISearchResponse(BaseModel):
    results: list[dict]


class AICommentaryResponse(BaseModel):
    commentary: str


class AIAnalyzeResponse(BaseModel):
    summary: str
    attack_chains: list[dict]
    priority_fixes: list
    web_results: list[dict]
    ai_analysis: dict


class AIStatusResponse(BaseModel):
    status: str
    message: str
    provider: str | None = None
    model: str | None = None
    llm_status: str | None = None
    tor_status: str | None = None
    runner_status: str | None = None


@app.post("/api/agent/sessions/{session_id}/message", response_model=AgentMessageOut)
async def post_agent_message(
    session_id: UUID,
    message: str = Form(""),
    strategy: str = Form("standard"),
    vector: str = Form("web"),
    target_uri: Optional[str] = Form(None),
    scope_policy_id: Optional[UUID] = Form(None),
    files: list[UploadFile] = File([]),
):
    # Placeholder for file handling
    for file in files:
        content = await file.read()
        # In a real app, you'd save this to a secure location
        # and pass the reference to the agent.
        message += f"\n\n--- Attached File: {file.filename} ---\n{content.decode()[:2000]}\n--- End File ---"

    async with AsyncSessionLocal() as db:
        try:
            result = await handle_message(
                db,
                session_id,
                message,
                scope_policy_id,
                strategy,
                vector,
                target_uri,
            )
            return {
                "session_id": session_id,
                "response": result["response"],
                "pending_actions": result["actions"],
                "sources": result["sources"],
                "suggested_runner": "python" if "python" in result["response"].lower() else None,
            }
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))
