from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe

import bcrypt
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from .. import models
from ..core.config import settings
from ..core.demo import DEMO_CATALOG_SLUG, DEMO_USER_EMAIL
from ..database import get_db
from ..schemas.auth import LoginRequest, RegisterRequest


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed_password.encode("utf-8"))


def register_user(data: RegisterRequest, db: Session) -> models.User:
    if data.email.strip().casefold() in {DEMO_USER_EMAIL, DEMO_CATALOG_SLUG}:
        raise HTTPException(status_code=400, detail="El correo está reservado")
    existing_user = (
        db.query(models.User).filter(models.User.email == data.email).first()
    )
    if existing_user:
        raise HTTPException(status_code=400, detail="El correo ya está registrado")

    user = models.User(email=data.email, password=hash_password(data.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(data: LoginRequest, db: Session) -> models.User:
    if data.email.strip().casefold() in {DEMO_USER_EMAIL, DEMO_CATALOG_SLUG}:
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos")
    user = db.query(models.User).filter(models.User.email == data.email).first()
    if not user or not verify_password(data.password, user.password):
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos")
    return user


SESSION_COOKIE = "__Host-precioinbox-session"
SESSION_DURATION = timedelta(days=7)


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _token_hash(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def require_trusted_origin(request: Request) -> None:
    if request.headers.get("origin") not in settings.cors_origins:
        raise HTTPException(status_code=403, detail="Origen no permitido")


def start_session(user_id: int, db: Session) -> str:
    token = token_urlsafe(32)
    db.add(
        models.UserSession(
            token_hash=_token_hash(token),
            user_id=user_id,
            expires_at=_now() + SESSION_DURATION,
        )
    )
    db.commit()
    return token


def delete_session(request: Request, db: Session) -> None:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        db.query(models.UserSession).filter_by(token_hash=_token_hash(token)).delete()


def session_user_id(
    request: Request, response: Response, db: Session = Depends(get_db)
) -> int | None:
    response.headers["Cache-Control"] = "private, no-store"
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        session = db.get(models.UserSession, _token_hash(token))
        if session and session.expires_at > _now():
            return session.user_id
    return None


def require_user_id(
    request: Request, user_id: int | None = Depends(session_user_id)
) -> int:
    if user_id is None:
        raise HTTPException(status_code=401, detail="Inicia sesión")
    if request.method in {"POST", "PUT", "DELETE"}:
        require_trusted_origin(request)
    return user_id
