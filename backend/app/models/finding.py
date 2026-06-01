from sqlalchemy import Column, String, Float, Boolean, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.database import Base
import uuid

class Finding(Base):
    __tablename__ = "findings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scan_id = Column(UUID(as_uuid=True), ForeignKey("scans.id"), nullable=False)
    service = Column(String(255))
    port = Column(String(10), nullable=True)
    cve_id = Column(String(30), nullable=True)
    cvss_score = Column(Float, nullable=True)
    severity = Column(String(20), nullable=True)
    description = Column(Text, nullable=True)
    actively_exploited = Column(Boolean, default=False)
    exploit_available = Column(Boolean, default=False)
    exploit_url = Column(String(500), nullable=True)
    risk_score = Column(Float, nullable=True)
    score_explanation = Column(Text, nullable=True)
    remediation = Column(Text, nullable=True)
    patch_url = Column(String(500), nullable=True)
    scanner_source = Column(String(50), nullable=True)
    raw_output = Column(Text, nullable=True)

    scan = relationship("Scan", back_populates="findings")
