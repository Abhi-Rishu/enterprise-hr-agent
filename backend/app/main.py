from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend.app.api.v1.auth import (
    router as auth_router,
)

from backend.app.api.v1.employees import (
    router as employee_router,
)

from backend.app.api.v1.attendance import (
    router as attendance_router,
)

from backend.app.api.v1.leave import (
    router as leave_router,
)

from backend.app.api.v1.payroll import (
    router as payroll_router,
)

from backend.app.api.v1.chat import (
    router as chat_router,
)

from backend.app.core.config import settings

from backend.app.core.authorization import (
    AuthorizationDenied,
)


app = FastAPI(
    title=settings.app_name,
    description=(
        "Enterprise HR and Workforce Intelligence API"
    ),
    version=settings.app_version,
)


app.include_router(
    auth_router,
    prefix="/api/v1",
)

app.include_router(
    employee_router,
    prefix="/api/v1",
)

app.include_router(
    attendance_router,
    prefix="/api/v1",
)

app.include_router(
    leave_router,
    prefix="/api/v1",
)

app.include_router(
    payroll_router,
    prefix="/api/v1",
)

app.include_router(
    chat_router,
    prefix="/api/v1",
)


@app.middleware("http")
async def prevent_chat_response_caching(
    request: Request,
    call_next,
):

    response = await call_next(request)

    if (
        request.url.path.rstrip("/")
        == "/api/v1/chat"
    ):

        response.headers["Cache-Control"] = "no-store"

    return response


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    request: Request,
    exc: RequestValidationError,
):

    return JSONResponse(
        status_code=422,
        content={
            "detail": "Invalid request data."
        },
    )


@app.exception_handler(AuthorizationDenied)
async def authorization_error_handler(
    request: Request,
    exc: AuthorizationDenied,
):

    return JSONResponse(
        status_code=403,
        content={
            "detail": (
                "You do not have permission "
                "to perform this action."
            ),
        },
        headers={
            "Cache-Control": "no-store",
        },
    )


@app.get("/", tags=["General"])
def root():

    return {
        "application": settings.app_name,
        "version": settings.app_version,
        "message": "Welcome to WorkforceIQ AI",
    }


@app.get("/health", tags=["Health"])
def health_check():

    return {
        "status": "healthy",
        "version": settings.app_version,
    }