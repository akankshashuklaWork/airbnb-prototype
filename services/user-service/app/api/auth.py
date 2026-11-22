"""POST /auth/login (ours, assumption G4)."""
from __future__ import annotations

from typing import Annotated

from api_contract import ok
from fastapi import APIRouter, Depends, Request

from ..domain.users import UserService
from ..models.guest import LoginRequest
from .deps import get_service

router = APIRouter(tags=["auth"])


@router.post("/auth/login")
def login(body: LoginRequest, request: Request, service: Annotated[UserService, Depends(get_service)]):
    return ok(request, service.login(body.email, body.password, body.role))
