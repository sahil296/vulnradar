from uuid import UUID

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.database import AsyncSessionLocal
from app.ai.custom_agent_client import chat
from app.schemas.file import FileAnalyzeOut, FileArtifactOut, FileDeleteOut, FileMarkdownOut, FileSummaryOut
from app.services.file_service import (
    FileValidationError,
    delete_file,
    get_file,
    get_markdown,
    get_summary,
    list_files,
    reprocess_file,
    store_upload,
)

router = APIRouter(prefix="/api/files", tags=["File Intelligence"])


@router.post("/upload", response_model=FileArtifactOut)
async def upload_file(file: UploadFile = File(...)):
    async with AsyncSessionLocal() as db:
        try:
            return await store_upload(db, file)
        except FileValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("", response_model=list[FileArtifactOut])
async def files_index():
    async with AsyncSessionLocal() as db:
        return await list_files(db)


@router.get("/{file_id}", response_model=FileArtifactOut)
async def file_detail(file_id: UUID):
    async with AsyncSessionLocal() as db:
        artifact = await get_file(db, file_id)
        if not artifact:
            raise HTTPException(status_code=404, detail="File not found")
        return artifact


@router.get("/{file_id}/markdown", response_model=FileMarkdownOut)
async def file_markdown(file_id: UUID):
    async with AsyncSessionLocal() as db:
        markdown = await get_markdown(db, file_id)
        if markdown is None:
            raise HTTPException(status_code=404, detail="Markdown not found")
        return FileMarkdownOut(id=file_id, markdown=markdown)


@router.get("/{file_id}/summary", response_model=FileSummaryOut)
async def file_summary(file_id: UUID):
    async with AsyncSessionLocal() as db:
        summary = await get_summary(db, file_id)
        if summary is None:
            raise HTTPException(status_code=404, detail="File not found")
        return FileSummaryOut(id=file_id, summary=summary)


@router.post("/{file_id}/analyze", response_model=FileAnalyzeOut)
async def file_analyze(file_id: UUID):
    async with AsyncSessionLocal() as db:
        artifact = await get_file(db, file_id)
        if not artifact:
            raise HTTPException(status_code=404, detail="File not found")
        markdown = await get_markdown(db, file_id)
        summary = await get_summary(db, file_id)
        if markdown is None:
            raise HTTPException(status_code=404, detail="Markdown not found")

    prompt = "\n\n".join([
        "Analyze this uploaded defensive cybersecurity document.",
        "Stay defensive, concise, and scoped to controlled labs or approved systems.",
        f"Filename: {artifact.original_filename}",
        f"Existing summary:\n{summary or 'No summary available.'}",
        f"Markdown excerpt:\n{markdown[:6000]}",
    ])
    analysis = await chat(prompt, strategy="standard", vector="file_intelligence")
    return FileAnalyzeOut(id=file_id, analysis=analysis)


@router.post("/{file_id}/reprocess", response_model=FileArtifactOut)
async def file_reprocess(file_id: UUID):
    async with AsyncSessionLocal() as db:
        try:
            artifact = await reprocess_file(db, file_id)
        except FileValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not artifact:
            raise HTTPException(status_code=404, detail="File not found")
        return artifact


@router.delete("/{file_id}", response_model=FileDeleteOut)
async def file_delete(file_id: UUID):
    async with AsyncSessionLocal() as db:
        deleted = await delete_file(db, file_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="File not found")
        return FileDeleteOut(id=file_id, deleted=True)
