from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import create_access_token, get_current_user
from app.features.auth.models import User
from app.features.auth.schemas import LoginRequest, TokenResponse, UserResponse
from app.features.auth.service import authenticate_user

router = APIRouter(prefix="/auth", tags=["auth"])

invalid_login_exception = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Incorrect username or password",
    headers={"WWW-Authenticate": "Bearer"},
)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    session: Annotated[Session, Depends(get_db)],
) -> TokenResponse:
    user = authenticate_user(session, payload.username, payload.password)
    if user is None:
        raise invalid_login_exception
    return TokenResponse(access_token=create_access_token(str(user.id)))


@router.get("/me", response_model=UserResponse)
def read_current_user(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    return user
