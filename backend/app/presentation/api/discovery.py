from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.database import SessionLocal, get_db
from backend.app.infrastructure.db.models import DBCandidateWork, DBNotebook, DBUser
from backend.app.services.discovery_service import build_notebook_discovery
from backend.app.utils.auth_helpers import get_current_user

router = APIRouter(prefix="/api/notebooks/{notebook_id}/discovery", tags=["discovery"])


def _get_owned_notebook(notebook_id: str, user_id: str, db: Session) -> DBNotebook:
    nb = (
        db.query(DBNotebook)
        .filter(DBNotebook.id == notebook_id, DBNotebook.user_id == user_id)
        .first()
    )
    if not nb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notebook not found.")
    return nb


async def _run_discovery_job(notebook_id: str) -> None:
    db = SessionLocal()
    try:
        await build_notebook_discovery(notebook_id, db)
    finally:
        db.close()


@router.get("")
async def get_discovery_bundle(
    notebook_id: str,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    nb = _get_owned_notebook(notebook_id, current_user.id, db)
    work_count = db.query(DBCandidateWork).filter(DBCandidateWork.notebook_id == notebook_id).count()
    if isinstance(nb.discovery_cache, dict) and nb.discovery_cache.get("work_count") == work_count:
        return nb.discovery_cache
    return await build_notebook_discovery(notebook_id, db)


@router.post("/build")
async def refresh_discovery_bundle(
    notebook_id: str,
    background_tasks: BackgroundTasks,
    async_mode: bool = False,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    _get_owned_notebook(notebook_id, current_user.id, db)
    if async_mode:
        background_tasks.add_task(_run_discovery_job, notebook_id)
        return {"status": "QUEUED", "notebook_id": notebook_id}
    return await build_notebook_discovery(notebook_id, db)
