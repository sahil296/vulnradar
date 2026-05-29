import json
import asyncio
from uuid import UUID
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import init_db, AsyncSessionLocal
from app.models.scan import Scan, ScanMode
from app.models.finding import Finding
from app.schemas.scan import ScanRequest, ScanResponse, ScanStatusResponse
from app.schemas.finding import FindingOut, ReportOut
from app.services.scan_service import run_scan
from app.services.websocket_service import manager
from app.metrics import metrics_endpoint, scans_total, active_scans

app = FastAPI(
    title="VulnRadar API",
    description="AI-Powered Network & Web Vulnerability Scanner",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup():
    await init_db()

# ─── ONLY PUBLIC ENDPOINT ───────────────────────────
@app.post("/api/scan", response_model=ScanResponse, tags=["Scanner"])
async def launch_scan(request: ScanRequest, background_tasks: BackgroundTasks):
    """
    Launch a vulnerability scan against a target.
    - **target**: IP address, CIDR range, or URL
    - **mode**: safe (passive) or aggressive (active)
    - **tools**: list of scanners to run
    """
    async with AsyncSessionLocal() as db:
        scan = Scan(
            target=request.target,
            mode=request.mode.value,
            tools=json.dumps([t.value for t in request.tools]),
            status="pending"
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
            [t.value for t in request.tools]
        )

        return ScanResponse(
            scan_id=scan.id,
            target=request.target,
            mode=request.mode.value,
            tools=[t.value for t in request.tools],
            status="pending",
            message=f"Scan launched. Connect to WebSocket /ws/{scan.id} for live progress."
        )

# ─── WEBSOCKET (frontend live feed) ─────────────────
@app.websocket("/ws/{scan_id}")
async def websocket_endpoint(websocket: WebSocket, scan_id: UUID):
    await manager.connect(scan_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(scan_id, websocket)

# ─── INTERNAL ENDPOINTS (frontend reads only) ───────
@app.get("/api/scan/{scan_id}", response_model=ScanStatusResponse, tags=["Internal"])
async def get_scan_status(scan_id: UUID):
    async with AsyncSessionLocal() as db:
        scan = await db.get(Scan, scan_id)
        findings_result = await db.execute(select(Finding).where(Finding.scan_id == scan_id))
        findings = findings_result.scalars().all()
        return ScanStatusResponse(
            scan_id=scan.id,
            status=scan.status.value,
            overall_risk=scan.overall_risk,
            composite_score=scan.composite_score,
            findings_count=len(findings),
            created_at=scan.created_at,
            completed_at=scan.completed_at
        )

@app.get("/api/scan/{scan_id}/report", response_model=ReportOut, tags=["Internal"])
async def get_report(scan_id: UUID):
    async with AsyncSessionLocal() as db:
        scan = await db.get(Scan, scan_id)
        result = await db.execute(select(Finding).where(Finding.scan_id == scan_id))
        findings = result.scalars().all()

        findings_out = [FindingOut.model_validate(f) for f in findings]
        return ReportOut(
            scan_id=scan.id,
            target=scan.target,
            mode=scan.mode.value,
            overall_risk=scan.overall_risk,
            composite_score=scan.composite_score,
            findings=findings_out,
            total_findings=len(findings_out),
            critical_count=sum(1 for f in findings_out if f.severity == "CRITICAL"),
            high_count=sum(1 for f in findings_out if f.severity == "HIGH"),
            medium_count=sum(1 for f in findings_out if f.severity == "MEDIUM"),
            low_count=sum(1 for f in findings_out if f.severity == "LOW"),
        )

@app.get("/api/scans", tags=["Internal"])
async def list_scans():
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Scan).order_by(Scan.created_at.desc()).limit(50))
        scans = result.scalars().all()
        return [{"id": str(s.id), "target": s.target, "mode": s.mode, "status": s.status, "overall_risk": s.overall_risk, "created_at": str(s.created_at)} for s in scans]

@app.get("/health", tags=["System"])
async def health():
    return {"status": "healthy", "service": "VulnRadar API"}

@app.get("/metrics", tags=["System"])
async def metrics():
    return await metrics_endpoint()

async def run_scan_with_db(scan_id, target, mode, tools):
    async with AsyncSessionLocal() as db:
        await run_scan(scan_id, target, mode, tools, db)
        active_scans.dec()