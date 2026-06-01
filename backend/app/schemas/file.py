from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import AliasChoices, BaseModel, Field


class FileArtifactOut(BaseModel):
    id: UUID
    original_filename: str
    content_type: str | None
    extension: str
    size_bytes: int
    sha256: str
    status: str
    summary: str | None
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        validation_alias=AliasChoices("file_metadata", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
        populate_by_name = True


class FileMarkdownOut(BaseModel):
    id: UUID
    markdown: str


class FileSummaryOut(BaseModel):
    id: UUID
    summary: str


class FileAnalyzeOut(BaseModel):
    id: UUID
    analysis: str


class FileDeleteOut(BaseModel):
    id: UUID
    deleted: bool
