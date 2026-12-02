"""Simple admin credential check endpoint."""

import hmac

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.config import settings

router = APIRouter(prefix="/api/auth", tags=["auth"])


class AdminLoginRequest(BaseModel):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


@router.post("/login")
def admin_login(payload: AdminLoginRequest):
    """Verify basic admin ID and password against configured settings."""
    user_ok = hmac.compare_digest(payload.username.strip(), settings.admin_username)
    pass_ok = hmac.compare_digest(payload.password, settings.admin_password)
    if not (user_ok and pass_ok):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid admin ID or password",
        )
    return {"authenticated": True, "username": settings.admin_username}
