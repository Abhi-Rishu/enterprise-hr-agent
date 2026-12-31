import logging

from collections.abc import Callable

from pydantic import (
    BaseModel,
    ValidationError,
)

from sqlalchemy.orm import Session

from backend.app.core.authorization import (
    AuthorizationDenied,
)

from backend.app.db.session import SessionLocal

from backend.app.mcp_integration.schemas import (
    MCPErrorCode,
    MCPToolResponse,
)

from backend.app.services.employee_service import (
    EmployeeNotFound,
)


logger = logging.getLogger(__name__)


def execute_read_operation(
    operation: Callable[
        [Session],
        BaseModel | list[BaseModel],
    ],
) -> MCPToolResponse:

    try:

        with SessionLocal() as db:

            result = operation(db)

            if isinstance(result, BaseModel):

                data = result.model_dump(
                    mode="json"
                )

            elif isinstance(result, list) and all(
                isinstance(item, BaseModel)
                for item in result
            ):

                data = {
                    "items": [
                        item.model_dump(
                            mode="json"
                        )
                        for item in result
                    ]
                }

            else:

                raise TypeError(
                    "Unsupported MCP result type."
                )

            return MCPToolResponse(
                success=True,
                data=data,
            )

    except AuthorizationDenied:

        return MCPToolResponse(
            success=False,

            error_code=(
                MCPErrorCode.ACCESS_DENIED
            ),

            message=(
                "You are not authorized "
                "to access this information."
            ),
        )

    except EmployeeNotFound:

        return MCPToolResponse(
            success=False,

            error_code=MCPErrorCode.NOT_FOUND,

            message="Employee not found.",
        )

    except ValidationError:

        return MCPToolResponse(
            success=False,

            error_code=(
                MCPErrorCode.INVALID_ARGUMENTS
            ),

            message="Invalid tool arguments.",
        )

    except Exception as exc:

        logger.error(
            "MCP tool execution failed: %s",
            type(exc).__name__,
        )

        return MCPToolResponse(
            success=False,

            error_code=MCPErrorCode.TOOL_ERROR,

            message=(
                "Unable to retrieve the "
                "requested information."
            ),
        )