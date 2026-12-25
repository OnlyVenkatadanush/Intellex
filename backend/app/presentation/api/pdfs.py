import hashlib
import re
import uuid
from typing import List

import structlog
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.database import get_db
from backend.app.infrastructure.db.models import DBNotebook, DBNotebookPDF, DBUser, DBWorkPassage
from backend.app.infrastructure.vector.chunker import chunk_text, count_tokens
from backend.app.infrastructure.vector.qdrant_store import vector_store
from backend.app.utils.auth_helpers import get_current_user
from backend.app.utils.document_parsers import DocumentParser
from backend.app.utils.prompt_guard import sanitize_untrusted_text

router = APIRouter(prefix="/api/notebooks/{notebook_id}/pdfs", tags=["notebook-pdfs"])
logger = structlog.get_logger(__name__)


class PdfTogglePayload(BaseModel):
    selected: bool


class NotebookPdfResponse(BaseModel):
    id: str
    notebook_id: str
    filename: str
    size_bytes: int
    total_tokens: int
    chunk_count: int
    selected: bool
    summary: str | None = None
    reused: bool = False


def _sanitize_filename(filename: str) -> str:
    cleaned = re.sub(r"[/\\]", "_", filename or "document.pdf")
    cleaned = re.sub(r"[^\w\s.\-]", "", cleaned)
    return cleaned[:255] or "document.pdf"


def _get_owned_notebook(notebook_id: str, user_id: str, db: Session) -> DBNotebook:
    nb = (
        db.query(DBNotebook)
        .filter(DBNotebook.id == notebook_id, DBNotebook.user_id == user_id)
        .first()
    )
    if not nb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notebook not found.")
    return nb


@router.post("", response_model=NotebookPdfResponse, status_code=status.HTTP_201_CREATED)
async def upload_notebook_pdf(
    notebook_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    _get_owned_notebook(notebook_id, current_user.id, db)

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded PDF is empty.")
    if len(raw_bytes) > settings.MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="PDF exceeds size limit.")

    safe_name = _sanitize_filename(file.filename or "paper.pdf")
    if not safe_name.lower().endswith(".pdf") or not raw_bytes.startswith(b"%PDF"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only valid PDF files are supported.")

    file_hash = hashlib.sha256(raw_bytes).hexdigest()

    already_in_nb = (
        db.query(DBNotebookPDF)
        .filter(DBNotebookPDF.notebook_id == notebook_id, DBNotebookPDF.file_hash == file_hash)
        .first()
    )
    if already_in_nb:
        return NotebookPdfResponse(
            id=already_in_nb.id,
            notebook_id=already_in_nb.notebook_id,
            filename=already_in_nb.filename,
            size_bytes=already_in_nb.size_bytes,
            total_tokens=already_in_nb.total_tokens,
            chunk_count=already_in_nb.chunk_count,
            selected=already_in_nb.selected,
            summary=already_in_nb.summary,
            reused=True,
        )

    existing_user_pdf = (
        db.query(DBNotebookPDF)
        .filter(DBNotebookPDF.user_id == current_user.id, DBNotebookPDF.file_hash == file_hash)
        .first()
    )

    reused = False
    if existing_user_pdf:
        existing_passages = (
            db.query(DBWorkPassage)
            .filter(DBWorkPassage.pdf_id == existing_user_pdf.id)
            .order_by(DBWorkPassage.chunk_index.asc())
            .all()
        )
        if existing_passages:
            reused = True
            chunks = [
                {"chunk_index": p.chunk_index, "text": p.passage_text, "token_count": p.token_count}
                for p in existing_passages
            ]
            total_tokens = existing_user_pdf.total_tokens
            summary = existing_user_pdf.summary

    if not reused:
        extracted = sanitize_untrusted_text(DocumentParser.parse_pdf(raw_bytes), max_chars=250000)
        if not extracted or extracted.startswith("Error parsing PDF"):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Could not extract text from PDF.")
        total_tokens = count_tokens(extracted)
        chunks = chunk_text(extracted, max_tokens=380, overlap_tokens=40)
        if not chunks:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="PDF contains no indexable text.")
        summary = chunks[0]["text"][:400]

    pdf_id = str(uuid.uuid4())
    qdrant_doc_id = f"pdf:{pdf_id}"
    db_pdf = DBNotebookPDF(
        id=pdf_id,
        notebook_id=notebook_id,
        user_id=current_user.id,
        filename=safe_name,
        file_hash=file_hash,
        size_bytes=len(raw_bytes),
        total_tokens=total_tokens,
        chunk_count=len(chunks),
        selected=True,
        summary=summary,
        qdrant_doc_id=qdrant_doc_id,
    )
    db.add(db_pdf)
    db.flush()

    qdrant_payloads = []
    for ch in chunks:
        passage_id = str(uuid.uuid4())
        db.add(
            DBWorkPassage(
                id=passage_id,
                notebook_id=notebook_id,
                work_id=None,
                pdf_id=pdf_id,
                source_scope="uploaded_pdf",
                chunk_index=ch["chunk_index"],
                passage_text=ch["text"],
                token_count=ch["token_count"],
            )
        )
        qdrant_payloads.append(
            {
                "id": passage_id,
                "doc_id": qdrant_doc_id,
                "pdf_id": pdf_id,
                "source_scope": "uploaded_pdf",
                "source_title": safe_name,
                "source_url": "",
                "chunk_index": ch["chunk_index"],
                "passage_text": ch["text"],
            }
        )

    await vector_store.upsert_passages(current_user.id, notebook_id, qdrant_payloads)
    db.commit()
    logger.info("notebook_pdf_uploaded", notebook_id=notebook_id, pdf_id=pdf_id, chunks=len(chunks), reused=reused)

    return NotebookPdfResponse(
        id=pdf_id,
        notebook_id=notebook_id,
        filename=safe_name,
        size_bytes=len(raw_bytes),
        total_tokens=total_tokens,
        chunk_count=len(chunks),
        selected=True,
        summary=summary,
        reused=reused,
    )


@router.get("", response_model=List[NotebookPdfResponse])
async def list_notebook_pdfs(
    notebook_id: str,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    _get_owned_notebook(notebook_id, current_user.id, db)
    rows = (
        db.query(DBNotebookPDF)
        .filter(DBNotebookPDF.notebook_id == notebook_id, DBNotebookPDF.user_id == current_user.id)
        .order_by(DBNotebookPDF.created_at.desc())
        .all()
    )
    return [
        NotebookPdfResponse(
            id=r.id,
            notebook_id=r.notebook_id,
            filename=r.filename,
            size_bytes=r.size_bytes,
            total_tokens=r.total_tokens,
            chunk_count=r.chunk_count,
            selected=r.selected,
            summary=r.summary,
            reused=False,
        )
        for r in rows
    ]


@router.patch("/{pdf_id}", response_model=NotebookPdfResponse)
async def toggle_notebook_pdf(
    notebook_id: str,
    pdf_id: str,
    payload: PdfTogglePayload,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    _get_owned_notebook(notebook_id, current_user.id, db)
    row = (
        db.query(DBNotebookPDF)
        .filter(DBNotebookPDF.id == pdf_id, DBNotebookPDF.notebook_id == notebook_id, DBNotebookPDF.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PDF not found.")
    row.selected = payload.selected
    db.commit()
    return NotebookPdfResponse(
        id=row.id,
        notebook_id=row.notebook_id,
        filename=row.filename,
        size_bytes=row.size_bytes,
        total_tokens=row.total_tokens,
        chunk_count=row.chunk_count,
        selected=row.selected,
        summary=row.summary,
        reused=False,
    )


@router.delete("/{pdf_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_notebook_pdf(
    notebook_id: str,
    pdf_id: str,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    _get_owned_notebook(notebook_id, current_user.id, db)
    row = (
        db.query(DBNotebookPDF)
        .filter(DBNotebookPDF.id == pdf_id, DBNotebookPDF.notebook_id == notebook_id, DBNotebookPDF.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PDF not found.")
    qdrant_doc_id = row.qdrant_doc_id
    db.query(DBWorkPassage).filter(DBWorkPassage.pdf_id == pdf_id).delete()
    db.delete(row)
    db.commit()
    await vector_store.delete_doc_vectors(current_user.id, notebook_id, qdrant_doc_id)
