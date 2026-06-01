import asyncio
import csv
import hashlib
import json
import mimetypes
import re
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.file import FileArtifact

TEXT_EXTENSIONS = {
    ".md",
    ".txt",
    ".log",
    ".yml",
    ".yaml",
    ".toml",
    ".ini",
    ".cfg",
    ".conf",
}
SOURCE_EXTENSIONS = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "jsx",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".java": "java",
    ".go": "go",
    ".rs": "rust",
    ".rb": "ruby",
    ".php": "php",
    ".sh": "bash",
}


class FileValidationError(ValueError):
    pass


def _allowed_extensions() -> set[str]:
    return {ext.lower() if ext.startswith(".") else f".{ext.lower()}" for ext in settings.file_allowed_extensions}


def _storage_root() -> Path:
    root = Path(settings.file_storage_dir).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    (root / "raw").mkdir(exist_ok=True)
    (root / "markdown").mkdir(exist_ok=True)
    return root


def _safe_original_name(filename: str | None) -> str:
    cleaned = Path(filename or "upload").name
    cleaned = re.sub(r"[^A-Za-z0-9._ -]+", "_", cleaned).strip(" .")
    return cleaned[:500] or "upload"


def _ensure_inside(path: Path, root: Path) -> Path:
    resolved = path.resolve()
    if root not in resolved.parents and resolved != root:
        raise FileValidationError("Invalid storage path.")
    return resolved


async def list_files(db: AsyncSession) -> list[FileArtifact]:
    result = await db.execute(select(FileArtifact).order_by(FileArtifact.created_at.desc()).limit(100))
    return result.scalars().all()


async def get_file(db: AsyncSession, file_id: uuid.UUID) -> FileArtifact | None:
    return await db.get(FileArtifact, file_id)


async def store_upload(db: AsyncSession, upload: UploadFile) -> FileArtifact:
    original_filename = _safe_original_name(upload.filename)
    extension = Path(original_filename).suffix.lower()
    if extension not in _allowed_extensions():
        raise FileValidationError(f"Unsupported file type '{extension or 'unknown'}'.")

    root = _storage_root()
    artifact_id = uuid.uuid4()
    stored_filename = f"{artifact_id}{extension}"
    raw_path = _ensure_inside(root / "raw" / stored_filename, root)
    markdown_path = _ensure_inside(root / "markdown" / f"{artifact_id}.md", root)

    size_bytes = 0
    digest = hashlib.sha256()
    try:
        with raw_path.open("wb") as output:
            while True:
                chunk = await upload.read(1024 * 1024)
                if not chunk:
                    break
                size_bytes += len(chunk)
                if size_bytes > settings.file_max_size_bytes:
                    raise FileValidationError(f"File exceeds the {settings.file_max_size_bytes} byte limit.")
                digest.update(chunk)
                await asyncio.to_thread(output.write, chunk)
    except Exception:
        raw_path.unlink(missing_ok=True)
        raise

    if size_bytes == 0:
        raw_path.unlink(missing_ok=True)
        raise FileValidationError("Uploaded file is empty.")

    content_type = upload.content_type or mimetypes.guess_type(original_filename)[0] or "application/octet-stream"
    try:
        markdown, extracted_metadata = await asyncio.to_thread(_convert_to_markdown, raw_path, extension, original_filename)
        await asyncio.to_thread(markdown_path.write_text, markdown, "utf-8")
    except Exception:
        raw_path.unlink(missing_ok=True)
        markdown_path.unlink(missing_ok=True)
        raise

    file_metadata = {
        "original_filename": original_filename,
        "stored_filename": stored_filename,
        "converter": extracted_metadata.pop("converter", "text"),
        "line_count": markdown.count("\n") + 1 if markdown else 0,
        "word_count": len(re.findall(r"\w+", markdown)),
        "character_count": len(markdown),
        "vector_index_status": "not_indexed_phase_1_placeholder",
        **extracted_metadata,
    }
    artifact = FileArtifact(
        id=artifact_id,
        original_filename=original_filename,
        stored_filename=stored_filename,
        stored_path=str(raw_path),
        content_type=content_type,
        extension=extension,
        size_bytes=size_bytes,
        sha256=digest.hexdigest(),
        markdown_path=str(markdown_path),
        summary=_generate_summary(original_filename, markdown, file_metadata),
        file_metadata=file_metadata,
        status="ready",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(artifact)
    await db.commit()
    await db.refresh(artifact)
    return artifact


async def get_markdown(db: AsyncSession, file_id: uuid.UUID) -> str | None:
    artifact = await get_file(db, file_id)
    if not artifact or not artifact.markdown_path:
        return None
    path = _ensure_inside(Path(artifact.markdown_path), _storage_root())
    if not path.exists():
        return None
    return await asyncio.to_thread(path.read_text, "utf-8")


async def get_summary(db: AsyncSession, file_id: uuid.UUID) -> str | None:
    artifact = await get_file(db, file_id)
    if not artifact:
        return None
    return artifact.summary or ""


async def reprocess_file(db: AsyncSession, file_id: uuid.UUID) -> FileArtifact | None:
    artifact = await get_file(db, file_id)
    if not artifact:
        return None

    root = _storage_root()
    raw_path = _ensure_inside(Path(artifact.stored_path), root)
    if not raw_path.exists():
        raise FileValidationError("Stored file is missing.")

    markdown, extracted_metadata = await asyncio.to_thread(
        _convert_to_markdown,
        raw_path,
        artifact.extension,
        artifact.original_filename,
    )
    markdown_path = _ensure_inside(Path(artifact.markdown_path or root / "markdown" / f"{artifact.id}.md"), root)
    await asyncio.to_thread(markdown_path.write_text, markdown, "utf-8")

    file_metadata = {
        **(artifact.file_metadata or {}),
        "converter": extracted_metadata.pop("converter", "text"),
        "line_count": markdown.count("\n") + 1 if markdown else 0,
        "word_count": len(re.findall(r"\w+", markdown)),
        "character_count": len(markdown),
        "vector_index_status": "not_indexed_phase_1_placeholder",
        **extracted_metadata,
    }
    artifact.markdown_path = str(markdown_path)
    artifact.summary = _generate_summary(artifact.original_filename, markdown, file_metadata)
    artifact.file_metadata = file_metadata
    artifact.status = "ready"
    artifact.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(artifact)
    return artifact


async def delete_file(db: AsyncSession, file_id: uuid.UUID) -> bool:
    artifact = await get_file(db, file_id)
    if not artifact:
        return False
    root = _storage_root()
    for value in (artifact.stored_path, artifact.markdown_path):
        if value:
            _ensure_inside(Path(value), root).unlink(missing_ok=True)
    await db.delete(artifact)
    await db.commit()
    return True


def _convert_to_markdown(path: Path, extension: str, original_filename: str) -> tuple[str, dict]:
    if extension == ".md":
        return path.read_text("utf-8", errors="replace"), {"converter": "markdown_passthrough"}
    if extension in TEXT_EXTENSIONS:
        text = path.read_text("utf-8", errors="replace")
        return text, {"converter": "text"}
    if extension in SOURCE_EXTENSIONS:
        text = path.read_text("utf-8", errors="replace")
        language = SOURCE_EXTENSIONS[extension]
        return f"# {original_filename}\n\n```{language}\n{text}\n```\n", {"converter": "source_code", "language": language}
    if extension == ".csv":
        return _csv_to_markdown(path)
    if extension == ".json":
        try:
            data = json.loads(path.read_text("utf-8", errors="replace"))
        except json.JSONDecodeError as exc:
            raise FileValidationError("Invalid JSON file.") from exc
        return f"```json\n{json.dumps(data, indent=2, ensure_ascii=False)}\n```\n", {"converter": "json"}
    if extension == ".xml":
        text = path.read_text("utf-8", errors="replace")
        return f"```xml\n{text}\n```\n", {"converter": "xml"}
    if extension in {".html", ".htm"}:
        return _html_to_markdown(path)
    if extension == ".pdf":
        return _pdf_to_markdown(path)
    if extension == ".docx":
        return _docx_to_markdown(path)
    raise FileValidationError(f"Unsupported file type '{extension}'.")


def _csv_to_markdown(path: Path) -> tuple[str, dict]:
    with path.open("r", encoding="utf-8", errors="replace", newline="") as input_file:
        rows = list(csv.reader(input_file))
    if not rows:
        return "", {"converter": "csv", "rows": 0, "columns": 0}

    header = rows[0]
    body = rows[1:201]

    def cell(value: str) -> str:
        return str(value).replace("|", "\\|").replace("\n", " ").strip()

    lines = [
        "| " + " | ".join(cell(item) for item in header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    for row in body:
        padded = row + [""] * max(0, len(header) - len(row))
        lines.append("| " + " | ".join(cell(item) for item in padded[:len(header)]) + " |")
    return "\n".join(lines) + "\n", {"converter": "csv", "rows": len(rows), "columns": len(header)}


def _html_to_markdown(path: Path) -> tuple[str, dict]:
    html = path.read_text("utf-8", errors="replace")
    try:
        from markdownify import markdownify

        return markdownify(html, heading_style="ATX"), {"converter": "html_markdownify"}
    except Exception:
        from bs4 import BeautifulSoup

        return BeautifulSoup(html, "html.parser").get_text("\n"), {"converter": "html_text"}


def _pdf_to_markdown(path: Path) -> tuple[str, dict]:
    try:
        from pypdf import PdfReader
    except Exception as exc:
        raise FileValidationError("PDF conversion dependency is unavailable.") from exc

    reader = PdfReader(str(path))
    pages = []
    for index, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        pages.append(f"## Page {index}\n\n{text.strip()}")
    return "\n\n".join(pages).strip() + "\n", {"converter": "pdf", "pages": len(reader.pages)}


def _docx_to_markdown(path: Path) -> tuple[str, dict]:
    try:
        from docx import Document
    except Exception as exc:
        raise FileValidationError("DOCX conversion dependency is unavailable.") from exc

    document = Document(str(path))
    paragraphs = [paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip()]
    return "\n\n".join(paragraphs) + "\n", {"converter": "docx", "paragraphs": len(paragraphs)}


def _generate_summary(filename: str, markdown: str, metadata: dict) -> str:
    word_count = metadata.get("word_count", 0)
    line_count = metadata.get("line_count", 0)
    excerpt = " ".join(line.strip() for line in markdown.splitlines() if line.strip())[:900]
    if not excerpt:
        excerpt = "No extractable text content was found."
    return "\n".join([
        "Phase 1 summary placeholder.",
        f"File: {filename}",
        f"Extracted content: {word_count} words across {line_count} lines.",
        "AI summarisation and vector indexing will be connected in a later phase.",
        "",
        "Preview:",
        excerpt,
    ])
