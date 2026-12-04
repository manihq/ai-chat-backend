from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models import User
from app.rate_limit import LoginRateLimiter, get_login_limiter
from app.schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.security import (
    burn_password_check,
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    body: RegisterRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")

    user = User(email=email, name=body.name, password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # Two sign-ups with the same email at once: the unique index catches the second.
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists") from None
    db.refresh(user)
    return TokenResponse(access_token=create_access_token(user.id, settings), user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(
    body: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    limiter: LoginRateLimiter = Depends(get_login_limiter),
):
    email = body.email.lower()
    client_ip = request.client.host if request.client else "unknown"
    limit_key = f"{client_ip}|{email}"

    retry_after = limiter.retry_after(limit_key)
    if retry_after is not None:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many failed login attempts. Please wait a few minutes and try again.",
            headers={"Retry-After": str(retry_after)},
        )

    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        burn_password_check(body.password)
    # Same message (and about the same time) either way, so the API doesn't reveal
    # which emails are registered.
    if user is None or not verify_password(body.password, user.password_hash):
        limiter.record_failure(limit_key)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")

    limiter.reset(limit_key)
    return TokenResponse(access_token=create_access_token(user.id, settings), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
