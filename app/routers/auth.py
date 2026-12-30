from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas.auth import LoginRequest, RegisterRequest
from ..services import auth_service

router = APIRouter(prefix="/api", tags=["auth"])


@router.post("/register")
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    user = auth_service.register_user(data, db)
    return {"message": "Usuario creado", "id": user.id, "email": user.email}


@router.post("/login", dependencies=[Depends(auth_service.require_trusted_origin)])
def login(
    data: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    user = auth_service.authenticate_user(data, db)
    auth_service.delete_session(request, db)
    response.set_cookie(
        auth_service.SESSION_COOKIE,
        auth_service.start_session(user.id, db),
        max_age=int(auth_service.SESSION_DURATION.total_seconds()),
        secure=True,
        httponly=True,
        samesite="strict",
    )
    return {"message": "Login correcto", "id": user.id, "email": user.email}


@router.post("/logout", dependencies=[Depends(auth_service.require_trusted_origin)])
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    auth_service.delete_session(request, db)
    db.commit()
    response.delete_cookie(
        auth_service.SESSION_COOKIE, secure=True, httponly=True, samesite="strict"
    )
    return {"message": "Sesión cerrada"}
