from pydantic import BaseModel
from typing import Optional
from uuid import UUID

class FindingOut(BaseModel):
    id: UUID
    scan_id: UUID
    service: Optional[str]
    port: Optional[str]
    cve_id: Optional[str]
    cvss_score: Optional[float]
    severity: Optional[str]
    description: Optional[str]
    actively_exploited: bool
    exploit_available: bool
    exploit_url: Optional[str]
    risk_score: Optional[float]
    score_explanation: Optional[str] = None
    remediation: Optional[str]
    patch_url: Optional[str]
    scanner_source: Optional[str]

    class Config:
        from_attributes = True

class ReportOut(BaseModel):
    scan_id: UUID
    target: str
    mode: str
    overall_risk: Optional[str]
    composite_score: Optional[str]
    findings: list[FindingOut]
    total_findings: int
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
