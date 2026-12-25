import secrets
import uuid
from datetime import datetime, timezone
from urllib.parse import urlencode

import httpx
import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.database import get_db
from backend.app.domain.models import UserDomain
from backend.app.infrastructure.db.models import DBUser as User
from backend.app.infrastructure.db.repositories import SqlAlchemyUserRepository
from backend.app.schemas import Token, UserCreate, UserLogin, UserResponse
from backend.app.utils.auth_helpers import (
    create_access_token,
    get_current_user,
    get_password_hash,
    require_admin,
    verify_password,
)
from backend.app.utils.rate_limit import limiter

router = APIRouter(prefix="/api/auth", tags=["auth"])
logger = structlog.get_logger(__name__)
DUMMY_BCRYPT_HASH = get_password_hash("timing_oracle_mitigation_placeholder")


class RoleUpdatePayload(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=128)
    new_role: str = Field(..., pattern="^(Admin|Researcher)$")


def _set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.COOKIE_NAME,
        value=token,
        httponly=True,
        secure=settings.COOKIE_SECURE or settings.is_production,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
async def register(request: Request, user_in: UserCreate, db: Session = Depends(get_db)):
    repo = SqlAlchemyUserRepository(db)
    existing = await repo.get_by_email(user_in.email)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email already exists.",
        )

    user_domain = UserDomain(
        id=str(uuid.uuid4()),
        email=user_in.email,
        password_hash=get_password_hash(user_in.password),
        role="Researcher",
        created_at=datetime.now(timezone.utc),
    )
    saved = await repo.create(user_domain)
    logger.info("user_registered", user_id=saved.id, role=saved.role)
    return saved


@router.post("/login", response_model=Token)
@limiter.limit("10/minute")
async def login(request: Request, response: Response, credentials: UserLogin, db: Session = Depends(get_db)):
    repo = SqlAlchemyUserRepository(db)
    user = await repo.get_by_email(credentials.email)

    if not user or not user.password_hash:
        verify_password(credentials.password, DUMMY_BCRYPT_HASH)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not verify_password(credentials.password, user.password_hash):
        logger.warning("login_failed", user_id=user.id)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(
        data={"user_id": user.id, "email": user.email, "role": user.role}
    )
    _set_auth_cookie(response, token)
    logger.info("user_logged_in", user_id=user.id)
    return {"access_token": token, "token_type": "bearer"}


@router.post("/logout", status_code=status.HTTP_200_OK)
async def logout(response: Response):
    response.delete_cookie(key=settings.COOKIE_NAME, path="/")
    return {"status": "logged_out"}


@router.get("/providers", response_model=dict)
async def auth_providers():
    return {
        "google": bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET),
    }


@router.get("/google/login")
async def google_login():
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Google OAuth is not configured. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in backend/.env.",
        )
    state = secrets.token_urlsafe(24)
    params = urlencode(
        {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "access_type": "offline",
            "prompt": "select_account",
        }
    )
    resp = RedirectResponse(url=f"https://accounts.google.com/o/oauth2/v2/auth?{params}")
    resp.set_cookie(
        key="intellex_oauth_state",
        value=state,
        httponly=True,
        samesite="lax",
        max_age=600,
        path="/",
    )
    return resp


@router.get("/google/callback")
async def google_callback(
    request: Request,
    code: str = "",
    state: str = "",
    db: Session = Depends(get_db),
):
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="Google OAuth not configured.")

    cookie_state = request.cookies.get("intellex_oauth_state")
    if not cookie_state or not state or cookie_state != state:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid OAuth state.")
    if not code:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing OAuth authorization code.")

    async with httpx.AsyncClient(timeout=10.0) as client:
        token_res = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
        )
        if token_res.status_code != 200:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Google token exchange failed.")
        access_token = token_res.json().get("access_token")

        user_res = await client.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if user_res.status_code != 200:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Failed to fetch Google user profile.")
        email = (user_res.json().get("email") or "").strip().lower()

    if not email:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Google account email unavailable.")

    repo = SqlAlchemyUserRepository(db)
    user = await repo.get_by_email(email)
    if not user:
        user_domain = UserDomain(
            id=str(uuid.uuid4()),
            email=email,
            password_hash=None,
            role="Researcher",
            created_at=datetime.now(timezone.utc),
        )
        user = await repo.create(user_domain)

    jwt_token = create_access_token(data={"user_id": user.id, "email": user.email, "role": user.role})
    redirect = RedirectResponse(url=f"{settings.FRONTEND_URL.rstrip('/')}/workspace")
    _set_auth_cookie(redirect, jwt_token)
    redirect.delete_cookie(key="intellex_oauth_state", path="/")
    logger.info("user_logged_in_oauth", user_id=user.id)
    return redirect


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.put("/admin/users/role", response_model=dict)
async def update_user_role(
    payload: RoleUpdatePayload,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    user = db.query(User).filter(User.id == payload.user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    user.role = payload.new_role
    db.commit()
    logger.info("admin_role_updated", target_user_id=payload.user_id, new_role=payload.new_role)
    return {"message": f"User role updated to {payload.new_role}."}
