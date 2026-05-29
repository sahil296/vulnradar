from pydantic import BaseModel, field_validator
from typing import List, Optional
from enum import Enum
from uuid import UUID
from datetime import datetime

class ScanMode(str, Enum):
    safe = "safe"
    aggressive = "aggressive"

class ToolChoice(str, Enum):
    network = "network"
    web = "web"
    ssl = "ssl"
    dns = "dns"

class ScanRequest(BaseModel):
    target: str
    mode: ScanMode = ScanMode.safe
    tools: List[ToolChoice] = [ToolChoice.network, ToolChoice.ssl, ToolChoice.dns]

    @field_validator("target")
    @classmethod
    def validate_target(cls, v):
        import re
        ip_pattern = r"^(\d{1,3}\.){3}\d{1,3}(/\d{1,2})?$"
        domain_pattern = r"^(https?://)?([\w\-]+\.)+[\w]{2,}(/.*)?$"
        if not (re.match(ip_pattern, v) or re.match(domain_pattern, v)):
            raise ValueError("Target must be a valid IP address, CIDR range, or URL")
        return v

class ScanResponse(BaseModel):
    scan_id: UUID
    target: str
    mode: str
    tools: List[str]
    status: str
    message: str

class ScanStatusResponse(BaseModel):
    scan_id: UUID
    status: str
    overall_risk: Optional[str]
    composite_score: Optional[str]
    findings_count: int
    created_at: datetime
    completed_at: Optional[datetime]

    class Config:
        from_attributes = True