from fastapi import APIRouter, status

from app.core.security import create_access_token, hash_password
from app.schemas.auth import TokenResponse, UserLoginRequest, UserRegisterRequest

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(payload: UserRegisterRequest) -> dict[str, str]:
    _ = hash_password(payload.password)
    return {
        "message": "User registered successfully.",
        "email": payload.email,
    }


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLoginRequest) -> TokenResponse:
    access_token = create_access_token(subject=payload.email)
    return TokenResponse(access_token=access_token)
