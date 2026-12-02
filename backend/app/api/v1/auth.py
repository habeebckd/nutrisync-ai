from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response, status

from app.api.deps import CurrentUser, DbSession, client_ip
from app.core.rate_limit import rate_limit
from app.schemas.auth import (
    AuthResponse,
    LoginIn,
    PasswordResetConfirmIn,
    PasswordResetRequestIn,
    RefreshIn,
    RegisterIn,
    TokenPair,
    UserOut,
)
from app.services import auth as auth_service
from app.services.email import deliver

router = APIRouter(prefix="/auth", tags=["auth"])
limited = APIRouter(dependencies=[Depends(rate_limit("auth"))])


@limited.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterIn, db: DbSession, request: Request) -> AuthResponse:
    return auth_service.register(
        db, email=body.email, password=body.password, full_name=body.full_name, ip=client_ip(request)
    )


@limited.post("/login", response_model=AuthResponse)
def login(body: LoginIn, db: DbSession, request: Request) -> AuthResponse:
    return auth_service.login(db, email=body.email, password=body.password, ip=client_ip(request))


@limited.post("/refresh", response_model=TokenPair)
def refresh(body: RefreshIn, db: DbSession, request: Request) -> TokenPair:
    return auth_service.refresh(db, refresh_token=body.refresh_token, ip=client_ip(request))


@limited.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(body: RefreshIn, db: DbSession, request: Request) -> Response:
    auth_service.logout(db, refresh_token=body.refresh_token, ip=client_ip(request))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@limited.post("/password-reset/request", status_code=status.HTTP_202_ACCEPTED)
def password_reset_request(
    body: PasswordResetRequestIn, db: DbSession, request: Request, background: BackgroundTasks
) -> dict[str, str]:
    message = auth_service.request_password_reset(db, email=body.email, ip=client_ip(request))
    if message is not None:
        background.add_task(deliver, message)  # after the response, so timing reveals little
    return {"status": "accepted"}


@limited.post("/password-reset/confirm", status_code=status.HTTP_204_NO_CONTENT)
def password_reset_confirm(body: PasswordResetConfirmIn, db: DbSession, request: Request) -> Response:
    auth_service.confirm_password_reset(db, token=body.token, new_password=body.new_password, ip=client_ip(request))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@limited.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return auth_service.user_out(user)


router.include_router(limited)
