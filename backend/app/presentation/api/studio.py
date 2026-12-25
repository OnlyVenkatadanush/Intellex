from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.infrastructure.db.models import (
    DBCandidateWork,
    DBNotebook,
    DBNotebookPDF,
    DBResearchMemory,
    DBUser,
    DBWorkPassage,
)
from backend.app.services.methodology_service import build_phase2_bundle
from backend.app.services.studio_service import (
    add_memory,
    detect_cross_paper_contradictions,
    extract_smart_annotations,
    format_citation,
    generate_literature_review,
    list_claims_with_evidence,
    list_memories,
    verify_draft_text,
)
from backend.app.utils.auth_helpers import get_current_user

router = APIRouter(prefix="/api/notebooks/{notebook_id}", tags=["studio"])


def _get_owned_notebook(notebook_id: str, user_id: str, db: Session) -> DBNotebook:
    nb = (
        db.query(DBNotebook)
        .filter(DBNotebook.id == notebook_id, DBNotebook.user_id == user_id)
        .first()
    )
    if not nb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notebook not found.")
    return nb


class MemoryPayload(BaseModel):
    memory_type: str = Field("note", pattern="^(note|decision|rejected_method|open_question)$")
    content: str = Field(..., min_length=2, max_length=4000)


class CitationFormatPayload(BaseModel):
    style: str = Field("ieee", pattern="^(ieee|apa|mla|chicago|bibtex)$")


class DraftVerifyPayload(BaseModel):
    draft_text: str = Field(..., min_length=10, max_length=20000)


@router.get("/methodology")
async def get_methodology_and_novelty(
    notebook_id: str,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    _get_owned_notebook(notebook_id, current_user.id, db)
    return build_phase2_bundle(notebook_id, db)


@router.get("/studio/insights")
async def get_pdf_insights(
    notebook_id: str,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    _get_owned_notebook(notebook_id, current_user.id, db)
    works = db.query(DBCandidateWork).filter(DBCandidateWork.notebook_id == notebook_id).all()
    pdfs = db.query(DBNotebookPDF).filter(DBNotebookPDF.notebook_id == notebook_id).all()
    passages = db.query(DBWorkPassage).filter(DBWorkPassage.notebook_id == notebook_id).all()
    return {
        "contradictions": detect_cross_paper_contradictions(works),
        "annotations": extract_smart_annotations(works, pdfs, passages),
    }


@router.post("/studio/literature-review")
async def create_literature_review(
    notebook_id: str,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    _get_owned_notebook(notebook_id, current_user.id, db)
    return await generate_literature_review(notebook_id, db)


@router.post("/studio/format-citations")
async def format_notebook_citations(
    notebook_id: str,
    payload: CitationFormatPayload,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    _get_owned_notebook(notebook_id, current_user.id, db)
    works = (
        db.query(DBCandidateWork)
        .filter(DBCandidateWork.notebook_id == notebook_id)
        .order_by(DBCandidateWork.is_top_10.desc(), DBCandidateWork.rerank_score.desc())
        .limit(20)
        .all()
    )
    return {
        "style": payload.style,
        "citations": [{"work_id": w.id, "title": w.title, "formatted": format_citation(w, payload.style)} for w in works],
    }


@router.post("/studio/verify-draft")
async def verify_draft_citations(
    notebook_id: str,
    payload: DraftVerifyPayload,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    _get_owned_notebook(notebook_id, current_user.id, db)
    return verify_draft_text(notebook_id, payload.draft_text, db)


@router.get("/claims")
async def get_notebook_claims(
    notebook_id: str,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    _get_owned_notebook(notebook_id, current_user.id, db)
    return {"claims": list_claims_with_evidence(notebook_id, db)}


@router.get("/memory")
async def get_notebook_memory(
    notebook_id: str,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    _get_owned_notebook(notebook_id, current_user.id, db)
    return {"items": list_memories(notebook_id, current_user.id, db)}


@router.post("/memory", status_code=status.HTTP_201_CREATED)
async def create_notebook_memory(
    notebook_id: str,
    payload: MemoryPayload,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    _get_owned_notebook(notebook_id, current_user.id, db)
    return add_memory(notebook_id, current_user.id, payload.memory_type, payload.content, db)


@router.delete("/memory/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_notebook_memory(
    notebook_id: str,
    memory_id: str,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    _get_owned_notebook(notebook_id, current_user.id, db)
    row = (
        db.query(DBResearchMemory)
        .filter(
            DBResearchMemory.id == memory_id,
            DBResearchMemory.notebook_id == notebook_id,
            DBResearchMemory.user_id == current_user.id,
        )
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory item not found.")
    db.delete(row)
    db.commit()
