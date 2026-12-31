import logging
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
)
from sqlalchemy.orm import Session

from backend.app.agents.context import AgentContext
from backend.app.agents.tool_provider import ToolBackend

from backend.app.api.dependencies import (
    get_current_user,
)

from backend.app.core.authorization import (
    AuthorizationDenied,
)
from backend.app.core.config import settings

from backend.app.db.session import get_db

from backend.app.graph.supervisor import SupervisorAgent

from backend.app.schemas.chat import (
    ChatRequest,
    ChatResponse,
)

from backend.app.schemas.supervisor import (
    SupervisorStatus,
)

from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/chat",
    tags=["AI Chat"],
)


@router.post(
    "",
    response_model=ChatResponse,
    summary="Interact with WorkforceIQ AI",
    responses={
        401: {
            "description": "Authentication required."
        },
        403: {
            "description": "Access denied."
        },
        422: {
            "description": "Invalid chat request."
        },
        500: {
            "description": "Internal processing failure."
        },
        503: {
            "description": "AI service temporarily unavailable."
        },
    },
)
def chat(
    payload: ChatRequest,
    response: Response,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(get_current_user),
    ],
    db: Annotated[
        Session,
        Depends(get_db),
    ],
):

    response.headers["Cache-Control"] = "no-store"

    try:

        context = AgentContext(
            db=db,
            principal=principal,
        )

        tool_backend = ToolBackend(
            settings.hr_tool_backend
        )

        if tool_backend == ToolBackend.DIRECT:

            supervisor = SupervisorAgent(
                context=context,
            )

        else:

            supervisor = SupervisorAgent(
                context=context,
                tool_backend=tool_backend,
            )

        result = supervisor.run(
            payload.message
        )

    except AuthorizationDenied:

        raise

    except Exception as exc:

        logger.error(
            "Chat execution failed: %s",
            type(exc).__name__,
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to process your HR request.",
            headers={
                "Cache-Control": "no-store",
            },
        ) from None

    if result.agent_response is not None:

        access_denied = any(
            execution.error_code == "ACCESS_DENIED"
            for execution in (
                result.agent_response.tools_used
            )
        )

        if access_denied:

            raise AuthorizationDenied(
                "Access denied."
            )

    if result.llm_failure is not None:

        if result.llm_failure.potentially_retryable:

            raise HTTPException(
                status_code=503,
                detail=(
                    "The AI service is temporarily "
                    "unavailable. Please try again later."
                ),
                headers={
                    "Cache-Control": "no-store",
                },
            )

        raise HTTPException(
            status_code=500,
            detail="Unable to process your HR request.",
            headers={
                "Cache-Control": "no-store",
            },
        )

    if result.status == SupervisorStatus.FAILED:

        raise HTTPException(
            status_code=500,
            detail="Unable to process your HR request.",
            headers={
                "Cache-Control": "no-store",
            },
        )

    return ChatResponse(
        status=result.status,
        answer=result.answer,
        selected_agent=result.selected_agent,
    )