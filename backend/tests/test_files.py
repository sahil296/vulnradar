from io import BytesIO
from pathlib import Path

import pytest
from fastapi import UploadFile
from starlette.datastructures import Headers

from app.services.file_service import (
    FileValidationError,
    delete_file,
    get_markdown,
    get_summary,
    reprocess_file,
    store_upload,
)


class FakeDB:
    def __init__(self):
        self.items = {}

    def add(self, item):
        self.items[item.id] = item

    async def commit(self):
        return None

    async def refresh(self, item):
        return item

    async def get(self, model, item_id):
        return self.items.get(item_id)

    async def delete(self, item):
        self.items.pop(item.id, None)


def make_upload(filename, content, content_type="text/plain"):
    return UploadFile(
        file=BytesIO(content),
        filename=filename,
        headers=Headers({"content-type": content_type}),
    )


@pytest.fixture()
def file_settings(tmp_path, monkeypatch):
    monkeypatch.setattr("app.services.file_service.settings.file_storage_dir", str(tmp_path))
    monkeypatch.setattr("app.services.file_service.settings.file_max_size_bytes", 1024 * 1024)
    monkeypatch.setattr(
        "app.services.file_service.settings.file_allowed_extensions",
        [".txt", ".md", ".csv", ".json", ".html", ".py"],
    )
    return tmp_path


@pytest.mark.asyncio
async def test_allowed_upload_extracts_markdown_and_summary(file_settings):
    db = FakeDB()
    artifact = await store_upload(db, make_upload("notes.txt", b"Lab note\nOpen port 443 observed."))

    markdown = await get_markdown(db, artifact.id)
    summary = await get_summary(db, artifact.id)

    assert artifact.status == "ready"
    assert artifact.sha256
    assert "Open port 443" in markdown
    assert "Phase 1 summary placeholder" in summary
    assert artifact.file_metadata["word_count"] > 0


@pytest.mark.asyncio
async def test_unsupported_extension_is_rejected(file_settings):
    db = FakeDB()

    with pytest.raises(FileValidationError):
        await store_upload(db, make_upload("payload.exe", b"nope", "application/octet-stream"))


@pytest.mark.asyncio
async def test_reprocess_refreshes_markdown_and_summary(file_settings):
    db = FakeDB()
    artifact = await store_upload(db, make_upload("notes.md", b"# Old\n"))

    Path(artifact.stored_path).write_text("# Updated\nNew evidence.", encoding="utf-8")
    updated = await reprocess_file(db, artifact.id)
    markdown = await get_markdown(db, artifact.id)

    assert updated.updated_at >= artifact.created_at
    assert "New evidence" in markdown
    assert "Updated" in updated.summary


@pytest.mark.asyncio
async def test_delete_removes_database_record_and_files(file_settings):
    db = FakeDB()
    artifact = await store_upload(db, make_upload("notes.txt", b"delete me"))
    raw_path = Path(artifact.stored_path)
    markdown_path = Path(artifact.markdown_path)

    deleted = await delete_file(db, artifact.id)

    assert deleted is True
    assert artifact.id not in db.items
    assert not raw_path.exists()
    assert not markdown_path.exists()
