from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from fastapi import Response

scans_total = Counter("vulnradar_scans_total", "Total scans run", ["mode", "status"])
findings_total = Counter("vulnradar_findings_total", "Total findings discovered", ["severity"])
scan_duration = Histogram("vulnradar_scan_duration_seconds", "Scan duration in seconds", ["mode"])
active_scans = Gauge("vulnradar_active_scans", "Currently running scans")
risk_score_gauge = Gauge("vulnradar_last_risk_score", "Last scan composite risk score")

async def metrics_endpoint():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)