import json
from uuid import UUID
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.scan import Scan, ScanStatus
from app.models.finding import Finding
from app.scanners.network import NetworkScanner
from app.scanners.web import WebScanner
from app.scanners.ssl import SSLScanner
from app.scanners.dns import DNSScanner
from app.agent.orchestrator import run_agent
from app.services.websocket_service import manager

async def run_scan(scan_id: UUID, target: str, mode: str, tools: list, db: AsyncSession):
    try:
        scan = await db.get(Scan, scan_id)
        scan.status = ScanStatus.running
        await db.commit()

        await manager.broadcast(scan_id, {"event": "status", "message": "Scan started", "progress": 5})

        scanner_map = {
            "network": NetworkScanner,
            "web": WebScanner,
            "ssl": SSLScanner,
            "dns": DNSScanner
        }

        scan_results = []
        total_tools = len(tools)

        for i, tool in enumerate(tools):
            if tool in scanner_map:
                await manager.broadcast(scan_id, {
                    "event": "tool_start",
                    "message": f"Running {tool} scanner...",
                    "progress": int(10 + (i / total_tools) * 50)
                })

                scanner = scanner_map[tool](target, mode)
                result = await scanner.scan()
                scan_results.append(result)

                await manager.broadcast(scan_id, {
                    "event": "tool_done",
                    "message": f"{tool} scanner completed",
                    "progress": int(10 + ((i + 1) / total_tools) * 50)
                })

        await manager.broadcast(scan_id, {"event": "agent_start", "message": "AI Agent analysing findings...", "progress": 65})

        findings, overall_risk, composite_score = await run_agent(scan_results)

        await manager.broadcast(scan_id, {"event": "agent_done", "message": f"Agent found {len(findings)} findings", "progress": 85})

        for f in findings:
            finding = Finding(scan_id=scan_id, **f)
            db.add(finding)

        scan.status = ScanStatus.completed
        scan.overall_risk = overall_risk
        scan.composite_score = composite_score
        scan.completed_at = datetime.utcnow()
        await db.commit()

        await manager.broadcast(scan_id, {
            "event": "complete",
            "message": "Scan complete",
            "progress": 100,
            "overall_risk": overall_risk,
            "composite_score": composite_score,
            "findings_count": len(findings)
        })

    except Exception as e:
        scan = await db.get(Scan, scan_id)
        if scan:
            scan.status = ScanStatus.failed
            await db.commit()
        await manager.broadcast(scan_id, {"event": "error", "message": str(e), "progress": 0})