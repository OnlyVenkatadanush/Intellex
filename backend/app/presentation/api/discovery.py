from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.infrastructure.db.models import DBNotebook, DBUser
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


@router.get("")
async def get_discovery_bundle(
    notebook_id: str,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    _get_owned_notebook(notebook_id, current_user.id, db)
    return await build_notebook_discovery(notebook_id, db)


@router.post("/build")
async def refresh_discovery_bundle(
    notebook_id: str,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    _get_owned_notebook(notebook_id, current_user.id, db)
    return await build_notebook_discovery(notebook_id, db)
