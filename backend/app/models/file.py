import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class FileArtifact(Base):
    __tablename__ = "file_artifacts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    original_filename = Column(String(500), nullable=False)
    stored_filename = Column(String(255), nullable=False, unique=True)
    stored_path = Column(Text, nullable=False)
    content_type = Column(String(255), nullable=True)
    extension = Column(String(32), nullable=False, index=True)
    size_bytes = Column(Integer, nullable=False)
    sha256 = Column(String(64), nullable=False, index=True)
    markdown_path = Column(Text, nullable=True)
    summary = Column(Text, nullable=True)
    file_metadata = Column(JSON, default=dict, nullable=False)
    status = Column(String(50), nullable=False, default="ready", index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, nullable=False)
