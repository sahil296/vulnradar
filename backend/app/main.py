import json
import logging
import re
import time
from typing import Optional
from urllib.parse import quote_plus
from uuid import UUID

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Query, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.ai.attack_chains import detect_chains
from app.ai.commentary import get_commentary
from app.ai.custom_agent_client import analyze_scan, chat
from app.ai.model_client import is_available as model_is_available
from app.ai.research_client import tor_status
from app.ai.web_search import search_dark_web, search_vulnerability
from app.config import settings
from app.database import AsyncSessionLocal, init_db
from app.metrics import active_scans, metrics_endpoint, scans_total
from app.models.finding import Finding
from app.models.scan import Scan
from app.routers.files import router as files_router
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
from app.schemas.finding import FindingOut, ReportOut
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
from app.services.file_service import get_file, get_markdown, get_summary
from app.services.scan_service import run_scan
from app.services.websocket_service import manager

app = FastAPI(
    title="NEXUS API",
    description="AI-Powered Network & Web Vulnerability Scanner",
    version="5.0",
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

app.include_router(files_router)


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
            logger.exception(
                "%s | %s | %s | 500 | %.2fms",
                time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                request.method,
                request.url.path,
                duration,
            )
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
    log_fn(
        "%s | %s | %s | %s | %.2fms",
        time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        request.method,
        request.url.path,
        status,
        duration,
    )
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


class RuntimeCapability(BaseModel):
    key: str
    label: str
    available: bool
    phase: str
    message: str


class RuntimeCapabilitiesResponse(BaseModel):
    runtimes: list[RuntimeCapability]


class SafeIntelResponse(BaseModel):
    query: str
    mode: str
    results: list[dict]


def _is_generic_search_fallback(results: list[dict]) -> bool:
    return (
        len(results) == 1
        and str(results[0].get("title", "")).startswith("NVD search for ")
        and "DuckDuckGo search was unavailable" in str(results[0].get("snippet", ""))
    )


def _safe_public_intel_fallback(query: str, mode: str) -> list[dict]:
    encoded = quote_plus(query)
    if mode == "metadata":
        return [
            {
                "title": f"crt.sh certificate transparency search for {query}",
                "url": f"https://crt.sh/?q={encoded}",
                "snippet": "Public certificate transparency lookup for defensive asset inventory and exposed hostname review.",
            },
            {
                "title": f"WHOIS public metadata for {query}",
                "url": f"https://www.whois.com/whois/{encoded}",
                "snippet": "Public registration metadata lookup. Use only for approved defensive research and asset ownership review.",
            },
        ]
    return [
        {
            "title": f"SecurityHeaders public check for {query}",
            "url": f"https://securityheaders.com/?q={encoded}&followRedirects=on",
            "snippet": "Public HTTP security header check for defensive hardening review.",
        },
        {
            "title": f"urlscan.io public search for {query}",
            "url": f"https://urlscan.io/search/#domain:{encoded}",
            "snippet": "Public passive metadata search. Review only approved assets and public scan records.",
        },
    ]


@app.on_event("startup")
async def startup():
    await init_db()


async def _get_scan_or_404(scan_id: UUID) -> Scan:
    async with AsyncSessionLocal() as db:
        scan = await db.get(Scan, scan_id)
        if not scan:
            raise HTTPException(status_code=404, detail="Scan not found")
        return scan


async def _build_report(scan_id: UUID) -> ReportOut:
    async with AsyncSessionLocal() as db:
        scan = await db.get(Scan, scan_id)
        if not scan:
            raise HTTPException(status_code=404, detail="Scan not found")

        result = await db.execute(select(Finding).where(Finding.scan_id == scan_id))
        findings = result.scalars().all()
        findings_out = [FindingOut.model_validate(f) for f in findings]

        return ReportOut(
            scan_id=scan.id,
            target=scan.target,
            mode=scan.mode.value if hasattr(scan.mode, "value") else str(scan.mode),
            overall_risk=scan.overall_risk,
            composite_score=scan.composite_score,
            findings=findings_out,
            total_findings=len(findings_out),
            critical_count=sum(1 for f in findings_out if f.severity == "CRITICAL"),
            high_count=sum(1 for f in findings_out if f.severity == "HIGH"),
            medium_count=sum(1 for f in findings_out if f.severity == "MEDIUM"),
            low_count=sum(1 for f in findings_out if f.severity == "LOW"),
        )


def _format_report_context(report: ReportOut) -> str:
    findings = []
    for finding in report.findings[:20]:
        findings.append(
            "- "
            f"{finding.severity or 'UNKNOWN'} "
            f"{finding.cve_id or 'No CVE'} "
            f"{finding.service or 'service'}"
            f"{f' port {finding.port}' if finding.port else ''}: "
            f"{finding.description or 'No description'}"
        )

    return "\n".join([
        f"Target: {report.target}",
        f"Mode: {report.mode}",
        f"Overall risk: {report.overall_risk or 'UNKNOWN'}",
        f"Composite score: {report.composite_score or '0'}",
        f"Total findings: {report.total_findings}",
        "Findings:",
        *findings,
    ])


def _extract_cves(findings: list[dict]) -> list[str]:
    seen: set[str] = set()
    cves: list[str] = []
    for finding in findings:
        cve_id = str(finding.get("cve_id") or "")
        if re.match(r"^CVE-\d{4}-\d{4,}$", cve_id, flags=re.IGNORECASE) and cve_id not in seen:
            seen.add(cve_id)
            cves.append(cve_id)
        if len(cves) >= 3:
            break
    return cves


async def _file_context_for_agent(db, file_ids: list[UUID]) -> str:
    if not file_ids:
        return ""

    parts = []
    for file_id in file_ids[:5]:
        artifact = await get_file(db, file_id)
        if not artifact:
            continue
        summary = await get_summary(db, file_id) or ""
        markdown = await get_markdown(db, file_id) or ""
        parts.append("\n".join([
            f"## Uploaded File Context: {artifact.original_filename}",
            f"File ID: {artifact.id}",
            f"SHA-256: {artifact.sha256}",
            "Summary:",
            summary[:2000],
            "Markdown excerpt:",
            markdown[:4000],
        ]))

    if not parts:
        return ""
    return "\n\n".join(["\n\n## File Intelligence Context", *parts])


@app.post("/api/scan", response_model=ScanResponse, tags=["Scanner"])
async def launch_scan(request: ScanRequest, background_tasks: BackgroundTasks):
    async with AsyncSessionLocal() as db:
        scan = Scan(
            target=request.target,
            mode=request.mode.value,
            tools=json.dumps([t.value for t in request.tools]),
            status="pending",
        )
        db.add(scan)
        await db.commit()
        await db.refresh(scan)

        scans_total.labels(mode=request.mode.value, status="started").inc()
        active_scans.inc()

        background_tasks.add_task(
            run_scan_with_db,
            scan.id,
            request.target,
            request.mode.value,
            [t.value for t in request.tools],
        )

        return ScanResponse(
            scan_id=scan.id,
            target=request.target,
            mode=request.mode.value,
            tools=[t.value for t in request.tools],
            status="pending",
            message=f"Scan launched. Connect to WebSocket /ws/{scan.id} for live progress.",
        )


@app.websocket("/ws/agent/terminal/{runner}")
async def agent_terminal_endpoint(websocket: WebSocket, runner: str):
    await bridge_terminal(websocket, runner)


@app.websocket("/ws/agent/{session_id}")
async def agent_websocket_endpoint(websocket: WebSocket, session_id: UUID):
    await manager.connect(session_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(session_id, websocket)


@app.websocket("/ws/{scan_id}")
async def websocket_endpoint(websocket: WebSocket, scan_id: UUID):
    await manager.connect(scan_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(scan_id, websocket)


@app.get("/api/scan/{scan_id}", response_model=ScanStatusResponse, tags=["Internal"])
async def get_scan_status(scan_id: UUID):
    async with AsyncSessionLocal() as db:
        scan = await db.get(Scan, scan_id)
        if not scan:
            raise HTTPException(status_code=404, detail="Scan not found")

        findings_result = await db.execute(select(Finding).where(Finding.scan_id == scan_id))
        findings = findings_result.scalars().all()

        return ScanStatusResponse(
            scan_id=scan.id,
            status=scan.status.value if hasattr(scan.status, "value") else str(scan.status),
            overall_risk=scan.overall_risk,
            composite_score=scan.composite_score,
            findings_count=len(findings),
            created_at=scan.created_at,
            completed_at=scan.completed_at,
        )


@app.get("/api/scan/{scan_id}/report", response_model=ReportOut, tags=["Internal"])
async def get_report(scan_id: UUID):
    return await _build_report(scan_id)


@app.get("/api/scans", tags=["Internal"])
async def list_scans():
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Scan).order_by(Scan.created_at.desc()).limit(50))
        scans = result.scalars().all()
        response = []
        for scan in scans:
            counts = await db.execute(
                select(
                    func.count(Finding.id),
                    func.count(Finding.id).filter(Finding.severity == "CRITICAL"),
                    func.count(Finding.id).filter(Finding.severity == "HIGH"),
                    func.count(Finding.id).filter(Finding.severity == "MEDIUM"),
                    func.count(Finding.id).filter(Finding.severity == "LOW"),
                ).where(Finding.scan_id == scan.id)
            )
            total, critical, high, medium, low = counts.one()
            response.append({
                "id": str(scan.id),
                "target": scan.target,
                "mode": scan.mode.value if hasattr(scan.mode, "value") else str(scan.mode),
                "status": scan.status.value if hasattr(scan.status, "value") else str(scan.status),
                "overall_risk": scan.overall_risk,
                "composite_score": scan.composite_score,
                "findings_count": int(total or 0),
                "critical_count": int(critical or 0),
                "high_count": int(high or 0),
                "medium_count": int(medium or 0),
                "low_count": int(low or 0),
                "created_at": scan.created_at.isoformat() if scan.created_at else None,
                "completed_at": scan.completed_at.isoformat() if scan.completed_at else None,
            })
        return response


@app.post("/api/agent/sessions", response_model=AgentSessionOut, tags=["Agent"])
async def create_agent_session(request: AgentSessionCreate):
    async with AsyncSessionLocal() as db:
        return await create_session(db, request.title)


@app.get("/api/agent/dashboard", response_model=AgentDashboardOut, tags=["Agent"])
async def agent_dashboard():
    async with AsyncSessionLocal() as db:
        return await get_dashboard(db)


@app.post("/api/agent/scope", response_model=ScopePolicyOut, tags=["Agent"])
async def create_agent_scope(request: ScopePolicyIn):
    async with AsyncSessionLocal() as db:
        try:
            return await save_scope(db, request)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/agent/sessions/{session_id}/message", response_model=AgentMessageOut, tags=["Agent"])
async def agent_message(session_id: UUID, request: AgentMessageIn):
    async with AsyncSessionLocal() as db:
        try:
            file_context = await _file_context_for_agent(db, request.file_ids)
            message = request.message
            if request.operator_name:
                message = f"Operator: {request.operator_name}\n{message}"
            if request.agent_name:
                message = f"Agent display name requested by operator: {request.agent_name}\n{message}"
            if file_context:
                message = f"{message}\n{file_context}"
            return await handle_message(
                db,
                session_id,
                message,
                request.scope_policy_id,
                request.strategy,
                request.vector,
                request.target_uri,
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/agent/sessions/{session_id}/message", tags=["Agent"])
async def agent_message_with_files(
    session_id: UUID,
    message: str = Form(""),
    strategy: str = Form("standard"),
    vector: str = Form("web"),
    target_uri: Optional[str] = Form(None),
    scope_policy_id: Optional[UUID] = Form(None),
    files: list[UploadFile] = File(default=[]),
):
    for file in files:
        content = await file.read(min(settings.file_max_size_bytes, 20000))
        decoded = content.decode("utf-8", errors="replace")
        message += f"\n\n--- Attached File: {file.filename or 'attachment'} ---\n{decoded}\n--- End File ---"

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
                "session_id": str(session_id),
                "response": result["response"],
                "pending_actions": result["actions"],
                "sources": result["sources"],
                "suggested_runner": "python" if "python" in result["response"].lower() else None,
            }
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/agent/sessions/{session_id}/actions", response_model=AgentActionOut, tags=["Agent"])
async def create_agent_action(session_id: UUID, request: AgentActionCreate):
    async with AsyncSessionLocal() as db:
        try:
            return await propose_manual_action(db, session_id, request)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/agent/actions", response_model=list[AgentActionOut], tags=["Agent"])
async def agent_actions(status: str | None = None):
    async with AsyncSessionLocal() as db:
        return await list_actions(db, status)


@app.post("/api/agent/actions/{action_id}/approve", response_model=AgentJobOut, tags=["Agent"])
async def approve_agent_action(action_id: UUID):
    async with AsyncSessionLocal() as db:
        try:
            _, job = await approve_action(db, action_id)
            await manager.broadcast(job.session_id, {
                "event": "job_queued",
                "job_id": str(job.id),
                "action_id": str(action_id),
                "message": "Approved action queued for the Linux runner.",
            })
            return job
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/agent/actions/{action_id}/reject", response_model=AgentActionOut, tags=["Agent"])
async def reject_agent_action(action_id: UUID):
    async with AsyncSessionLocal() as db:
        try:
            action = await reject_action(db, action_id)
            await manager.broadcast(action.session_id, {
                "event": "action_rejected",
                "action_id": str(action.id),
                "message": "Action rejected.",
            })
            return action
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/agent/jobs/{job_id}", response_model=AgentJobOut, tags=["Agent"])
async def agent_job(job_id: UUID):
    async with AsyncSessionLocal() as db:
        job = await get_job(db, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Agent job not found")
        return job


@app.post("/ai/chat", response_model=AIChatResponse, tags=["AI"])
async def ai_chat(request: AIChatRequest):
    context = ""
    if request.scan_id:
        report = await _build_report(request.scan_id)
        context = _format_report_context(report)
    context_sources = [{"source": "scan_context", "snippet": context}] if context else None
    for cve_id in re.findall(r"CVE-\d{4}-\d{4,}", request.message, re.IGNORECASE)[:3]:
        cve_results = await search_vulnerability(cve_id)
        context_sources = context_sources or []
        for result in cve_results[:3]:
            context_sources.append({
                "source": "cve_lookup",
                "url": result.get("url"),
                "snippet": result.get("snippet") or result.get("title"),
            })
    response = await chat(request.message, sources=context_sources)
    return AIChatResponse(response=response, sources=[])


@app.post("/ai/analyze/{scan_id}", response_model=AIAnalyzeResponse, tags=["AI"])
async def ai_analyze(scan_id: UUID):
    report = await _build_report(scan_id)
    findings = [finding.model_dump(mode="json") for finding in report.findings]
    chains = detect_chains(findings, [])
    scan_data = {
        "scan_id": str(report.scan_id),
        "target": report.target,
        "mode": report.mode,
        "overall_risk": report.overall_risk,
        "composite_score": report.composite_score,
        "counts": {
            "total": report.total_findings,
            "critical": report.critical_count,
            "high": report.high_count,
            "medium": report.medium_count,
            "low": report.low_count,
        },
        "findings": findings,
        "detected_attack_chains": chains,
    }

    ai_result = await analyze_scan(scan_data)

    web_results: list[dict] = []
    for cve_id in _extract_cves(findings):
        for result in await search_vulnerability(cve_id):
            web_results.append({"query": cve_id, **result})

    return AIAnalyzeResponse(
        summary=str(ai_result.get("summary") or "AI service temporarily unavailable."),
        attack_chains=chains,
        priority_fixes=ai_result.get("priority_fixes") or [],
        web_results=web_results,
        ai_analysis=ai_result,
    )


@app.get("/ai/search", response_model=AISearchResponse, tags=["AI"])
async def ai_search(q: str = Query(..., min_length=1)):
    return AISearchResponse(results=await search_vulnerability(q))


@app.get("/ai/darkweb-search", response_model=AISearchResponse, tags=["AI"])
async def ai_darkweb_search(q: str = Query(..., min_length=1)):
    return AISearchResponse(results=await search_dark_web(q))


@app.get("/api/intel/cve", response_model=SafeIntelResponse, tags=["Intelligence"])
async def cve_lookup(q: str = Query(..., min_length=3)):
    results = await search_vulnerability(f"{q} NVD CISA KEV vendor advisory mitigation")
    return SafeIntelResponse(query=q, mode="cve_lookup", results=results)


@app.get("/api/intel/osint", response_model=SafeIntelResponse, tags=["Intelligence"])
async def safe_osint_lookup(q: str = Query(..., min_length=3)):
    results = await search_vulnerability(f"{q} security headers DNS certificate public metadata")
    if _is_generic_search_fallback(results):
        results = _safe_public_intel_fallback(q, "safe_osint")
    return SafeIntelResponse(query=q, mode="safe_osint", results=results)


@app.get("/api/intel/metadata", response_model=SafeIntelResponse, tags=["Intelligence"])
async def public_metadata_lookup(q: str = Query(..., min_length=3)):
    results = await search_vulnerability(f"{q} public metadata whois dns crt.sh security")
    if _is_generic_search_fallback(results):
        results = _safe_public_intel_fallback(q, "metadata")
    return SafeIntelResponse(query=q, mode="public_metadata", results=results)


@app.get("/api/runtime/capabilities", response_model=RuntimeCapabilitiesResponse, tags=["Runtime Labs"])
async def runtime_capabilities():
    return RuntimeCapabilitiesResponse(runtimes=[
        RuntimeCapability(
            key="linux",
            label="Linux Runner",
            available=True,
            phase="Phase 2",
            message="Available for approved, policy-checked lab commands.",
        ),
        RuntimeCapability(
            key="python",
            label="Python Runner",
            available=True,
            phase="Phase 2",
            message="Available for local helper scripts and defensive parsing tasks.",
        ),
        RuntimeCapability(
            key="windows",
            label="Windows Runner",
            available=False,
            phase="Phase 3 pending",
            message="Windows Runner is not provisioned yet.",
        ),
        RuntimeCapability(
            key="metasploit",
            label="Metasploit Lab",
            available=False,
            phase="Phase 3 pending",
            message="Metasploit Lab will be local-lab only and approval gated.",
        ),
    ])


@app.get("/ai/commentary", response_model=AICommentaryResponse, tags=["AI"])
async def ai_commentary(event: str = Query(...), data: str = Query("{}")):
    try:
        payload = json.loads(data)
        if not isinstance(payload, dict):
            payload = {"message": str(payload)}
    except json.JSONDecodeError:
        payload = {"message": data}

    return AICommentaryResponse(commentary=await get_commentary(event, payload))


@app.get("/ai/status", response_model=AIStatusResponse, tags=["AI"])
async def ai_status():
    model_ready = await model_is_available()
    current_tor_status = await tor_status()
    runner_status = "enabled" if settings.agent_runner_enabled else "disabled"
    return AIStatusResponse(
        status="ready",
        message=(
            f"Custom Agent ready: {settings.ai_model}"
            if model_ready
            else "Custom Agent ready; model provider offline, deterministic fallback enabled"
        ),
        provider="openai-compatible",
        model=settings.ai_model,
        llm_status="ready" if model_ready else "unavailable",
        tor_status=current_tor_status,
        runner_status=runner_status,
    )


@app.get("/health", tags=["System"])
async def health():
    return {"status": "healthy", "service": "VulnRadar API"}


@app.get("/metrics", tags=["System"])
async def metrics():
    return await metrics_endpoint()


async def run_scan_with_db(scan_id, target, mode, tools):
    async with AsyncSessionLocal() as db:
        try:
            await run_scan(scan_id, target, mode, tools, db)
        finally:
            active_scans.dec()
