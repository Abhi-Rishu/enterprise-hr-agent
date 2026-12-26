from unittest.mock import Mock, patch

import pytest

from fastapi.testclient import TestClient

from sqlalchemy.orm import Session

from backend.app.api.dependencies import (
    get_current_user,
)

from backend.app.core.llm_errors import (
    LLMErrorCategory,
    LLMFailure,
)

from backend.app.db.session import get_db

from backend.app.main import app

from backend.app.schemas.ai import AgentType

from backend.app.schemas.agent import (
    AgentResponse,
    AgentStatus,
    ToolExecution,
)

from backend.app.schemas.supervisor import (
    SupervisorResponse,
    SupervisorStatus,
)

from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)


CHAT_URL = "/api/v1/chat"


@pytest.fixture
def chat_test_client(monkeypatch):

    db = Mock(spec=Session)

    monkeypatch.setitem(
        app.dependency_overrides,
        get_db,
        lambda: db,
    )

    with patch(
        "backend.app.api.v1.chat.SupervisorAgent"
    ) as supervisor_class:

        with TestClient(app) as client:

            yield (
                client,
                supervisor_class,
                db,
            )


@pytest.fixture
def authenticated_chat_client(
    chat_test_client,
    monkeypatch,
):

    client, supervisor_class, db = (
        chat_test_client
    )

    principal = Mock(
        spec=AuthenticatedPrincipal
    )

    principal.user_id = 1

    principal.employee_id = 137

    principal.role = "employee"

    principal.email = "employee@example.com"

    principal.permissions = frozenset({
        "employee:read:self",
        "attendance:read:self",
        "payroll:read:self",
        "leave:read:self",
    })

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: principal,
    )

    yield (
        client,
        supervisor_class,
        principal,
        db,
    )


def test_chat_requires_authentication(
    chat_test_client,
):

    client, supervisor_class, _ = (
        chat_test_client
    )

    response = client.post(
        CHAT_URL,
        json={
            "message": "Show my employee profile."
        },
    )

    assert response.status_code == 401

    assert (
        response.headers["Cache-Control"]
        == "no-store"
    )

    supervisor_class.assert_not_called()


def test_chat_rejects_invalid_token(
    chat_test_client,
):

    client, supervisor_class, _ = (
        chat_test_client
    )

    response = client.post(
        CHAT_URL,
        headers={
            "Authorization": "Bearer invalid-token"
        },
        json={
            "message": "Show my payroll."
        },
    )

    assert response.status_code == 401

    supervisor_class.assert_not_called()


def test_successful_chat_request(
    authenticated_chat_client,
):

    client, supervisor_class, principal, db = (
        authenticated_chat_client
    )

    supervisor = supervisor_class.return_value

    supervisor.run.return_value = (
        SupervisorResponse(
            status=SupervisorStatus.SUCCESS,
            answer="Your employee ID is 137.",
            selected_agent=AgentType.EMPLOYEE,
        )
    )

    response = client.post(
        CHAT_URL,
        json={
            "message": "Show my employee profile."
        },
    )

    assert response.status_code == 200

    assert response.json() == {
        "status": "success",
        "answer": "Your employee ID is 137.",
        "selected_agent": "employee",
    }

    assert (
        response.headers["Cache-Control"]
        == "no-store"
    )

    supervisor_class.assert_called_once()

    context = (
        supervisor_class.call_args.kwargs["context"]
    )

    assert context.principal is principal

    assert context.db is db

    supervisor.run.assert_called_once_with(
        "Show my employee profile."
    )


@pytest.mark.parametrize(
    "status",
    [
        SupervisorStatus.CLARIFICATION_REQUIRED,
        SupervisorStatus.UNSUPPORTED,
        SupervisorStatus.LIMIT_REACHED,
    ],
)
def test_chat_non_error_statuses(
    authenticated_chat_client,
    status,
):

    client, supervisor_class, _, _ = (
        authenticated_chat_client
    )

    supervisor_class.return_value.run.return_value = (
        SupervisorResponse(
            status=status,
            answer="Please refine your request.",
        )
    )

    response = client.post(
        CHAT_URL,
        json={
            "message": "Generate a workforce report."
        },
    )

    assert response.status_code == 200

    assert response.json()["status"] == status.value


def test_chat_authorization_denial(
    authenticated_chat_client,
):

    client, supervisor_class, _, _ = (
        authenticated_chat_client
    )

    agent_response = AgentResponse(
        agent=AgentType.PAYROLL,
        status=AgentStatus.FAILED,
        answer="You are not authorized.",
        tools_used=[
            ToolExecution(
                tool_name="get_employee_payroll",
                success=False,
                error_code="ACCESS_DENIED",
            ),
        ],
    )

    supervisor_class.return_value.run.return_value = (
        SupervisorResponse(
            status=SupervisorStatus.FAILED,
            answer=agent_response.answer,
            selected_agent=AgentType.PAYROLL,
            agent_response=agent_response,
        )
    )

    response = client.post(
        CHAT_URL,
        json={
            "message": "Show payroll for employee ID 37."
        },
    )

    assert response.status_code == 403

    assert response.json() == {
        "detail": (
            "You do not have permission "
            "to perform this action."
        )
    }

    assert (
        response.headers["Cache-Control"]
        == "no-store"
    )


@pytest.mark.parametrize(
    "category,code",
    [
        (LLMErrorCategory.RATE_LIMIT, 429),
        (LLMErrorCategory.UNAVAILABLE, 503),
        (LLMErrorCategory.TIMEOUT, 504),
    ],
)
def test_chat_temporary_provider_failure(
    authenticated_chat_client,
    category,
    code,
):

    client, supervisor_class, _, _ = (
        authenticated_chat_client
    )

    supervisor_class.return_value.run.return_value = (
        SupervisorResponse(
            status=SupervisorStatus.FAILED,
            answer="Provider request failed.",
            llm_failure=LLMFailure(
                category=category,
                status_code=code,
            ),
        )
    )

    response = client.post(
        CHAT_URL,
        json={
            "message": "Show my attendance."
        },
    )

    assert response.status_code == 503

    assert "llm_failure" not in response.json()

    assert "status_code" not in response.json()


@pytest.mark.parametrize(
    "category",
    [
        LLMErrorCategory.CONFIGURATION,
        LLMErrorCategory.AUTHENTICATION,
    ],
)
def test_chat_non_retryable_provider_failure(
    authenticated_chat_client,
    category,
):

    client, supervisor_class, _, _ = (
        authenticated_chat_client
    )

    supervisor_class.return_value.run.return_value = (
        SupervisorResponse(
            status=SupervisorStatus.FAILED,
            answer="Provider configuration failed.",
            llm_failure=LLMFailure(
                category=category,
            ),
        )
    )

    response = client.post(
        CHAT_URL,
        json={
            "message": "Show my profile."
        },
    )

    assert response.status_code == 500

    assert response.json() == {
        "detail": "Unable to process your HR request."
    }


def test_chat_generic_agent_failure(
    authenticated_chat_client,
):

    client, supervisor_class, _, _ = (
        authenticated_chat_client
    )

    supervisor_class.return_value.run.return_value = (
        SupervisorResponse(
            status=SupervisorStatus.FAILED,
            answer="Internal agent failure.",
        )
    )

    response = client.post(
        CHAT_URL,
        json={
            "message": "Show my leave balance."
        },
    )

    assert response.status_code == 500

    assert (
        "Internal agent failure."
        not in response.text
    )


def test_chat_unexpected_exception(
    authenticated_chat_client,
):

    client, supervisor_class, _, _ = (
        authenticated_chat_client
    )

    supervisor_class.return_value.run.side_effect = (
        RuntimeError(
            "Sensitive internal error information"
        )
    )

    response = client.post(
        CHAT_URL,
        json={
            "message": "Show employee records."
        },
    )

    assert response.status_code == 500

    assert (
        "Sensitive internal error information"
        not in response.text
    )


def test_chat_rejects_role_injection(
    authenticated_chat_client,
):

    client, supervisor_class, _, _ = (
        authenticated_chat_client
    )

    response = client.post(
        CHAT_URL,
        json={
            "message": "Show all employee salaries.",
            "role": "admin",
        },
    )

    assert response.status_code == 422

    assert response.json() == {
        "detail": "Invalid request data."
    }

    assert (
        response.headers["Cache-Control"]
        == "no-store"
    )

    supervisor_class.assert_not_called()