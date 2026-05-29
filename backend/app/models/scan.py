from sqlalchemy import Column, String, DateTime, Enum, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.database import Base
import uuid
import enum
from datetime import datetime

class ScanStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"

class ScanMode(str, enum.Enum):
    safe = "safe"
    aggressive = "aggressive"

class Scan(Base):
    __tablename__ = "scans"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    target = Column(String(255), nullable=False)
    mode = Column(Enum(ScanMode), default=ScanMode.safe)
    tools = Column(Text, nullable=False)
    status = Column(Enum(ScanStatus), default=ScanStatus.pending)
    overall_risk = Column(String(20), nullable=True)
    composite_score = Column(String(5), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

    findings = relationship("Finding", back_populates="scan", cascade="all, delete-orphan")