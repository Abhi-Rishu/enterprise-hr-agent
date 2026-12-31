from unittest.mock import Mock

import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

import backend.app.api.v1.chat as chat_module

from backend.app.agents.tool_provider import ToolBackend

from backend.app.core.config import Settings

from backend.app.schemas.ai import AgentType

from backend.app.schemas.supervisor import (
    SupervisorResponse,
    SupervisorStatus,
)

from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)


# Configuration tests


def test_default_tool_backend(monkeypatch):

    monkeypatch.delenv(
        "HR_TOOL_BACKEND",
        raising=False,
    )

    settings = Settings(
        _env_file=None,
    )

    assert settings.hr_tool_backend == "direct"


@pytest.mark.parametrize(
    "backend",
    [
        "direct",
        "mcp",
    ],
)
def test_valid_tool_backend(
    monkeypatch,
    backend,
):

    monkeypatch.setenv(
        "HR_TOOL_BACKEND",
        backend,
    )

    settings = Settings(
        _env_file=None,
    )

    assert settings.hr_tool_backend == backend


def test_invalid_tool_backend(monkeypatch):

    monkeypatch.setenv(
        "HR_TOOL_BACKEND",
        "invalid",
    )

    with pytest.raises(ValidationError):

        Settings(
            _env_file=None,
        )


# API fixtures


@pytest.fixture
def principal():

    return Mock(
        spec=AuthenticatedPrincipal
    )


@pytest.fixture
def db():

    return Mock(
        spec=Session
    )


@pytest.fixture
def client(
    principal,
    db,
):

    app = FastAPI()

    app.include_router(
        chat_module.router,
        prefix="/api/v1",
    )

    app.dependency_overrides[
        chat_module.get_current_user
    ] = lambda: principal

    app.dependency_overrides[
        chat_module.get_db
    ] = lambda: db

    with TestClient(app) as test_client:

        yield test_client


@pytest.fixture
def supervisor_class(monkeypatch):

    supervisor = Mock()

    supervisor.run.return_value = (
        SupervisorResponse(
            status=SupervisorStatus.SUCCESS,
            answer="Synthetic employee response.",
            selected_agent=AgentType.EMPLOYEE,
        )
    )

    supervisor_class = Mock(
        return_value=supervisor
    )

    monkeypatch.setattr(
        chat_module,
        "SupervisorAgent",
        supervisor_class,
    )

    return supervisor_class


# API backend selection tests


@pytest.mark.parametrize(
    "backend",
    [
        "direct",
        "mcp",
    ],
)
def test_chat_uses_configured_backend(
    monkeypatch,
    client,
    principal,
    db,
    supervisor_class,
    backend,
):

    monkeypatch.setattr(
        chat_module.settings,
        "hr_tool_backend",
        backend,
    )

    response = client.post(
        "/api/v1/chat",
        json={
            "message": "Show my employee profile."
        },
    )

    assert response.status_code == 200

    assert response.json()["status"] == "success"

    assert (
        response.headers["Cache-Control"]
        == "no-store"
    )

    supervisor_class.assert_called_once()

    call_arguments = (
        supervisor_class.call_args.kwargs
    )

    context = call_arguments["context"]

    assert context.principal is principal

    assert context.db is db

    if backend == "mcp":

        assert (
            call_arguments["tool_backend"]
            == ToolBackend.MCP
        )

    else:

        assert (
            "tool_backend"
            not in call_arguments
        )

    supervisor_class.return_value.run.assert_called_once_with(
        "Show my employee profile."
    )


# Request security tests


@pytest.mark.parametrize(
    "field,value",
    [
        ("tool_backend", "direct"),
        ("hr_tool_backend", "direct"),
        ("role", "admin"),
    ],
)
def test_chat_rejects_untrusted_parameters(
    monkeypatch,
    client,
    supervisor_class,
    field,
    value,
):

    monkeypatch.setattr(
        chat_module.settings,
        "hr_tool_backend",
        "mcp",
    )

    response = client.post(
        "/api/v1/chat",
        json={
            "message": "Show my employee profile.",
            field: value,
        },
    )

    assert response.status_code == 422

    supervisor_class.assert_not_called()


def test_mcp_failure_does_not_fallback(
    monkeypatch,
    client,
    supervisor_class,
):

    monkeypatch.setattr(
        chat_module.settings,
        "hr_tool_backend",
        "mcp",
    )

    supervisor_class.side_effect = RuntimeError(
        "Internal simulated MCP failure."
    )

    response = client.post(
        "/api/v1/chat",
        json={
            "message": "Show my employee profile."
        },
    )

    assert response.status_code == 500

    assert response.json() == {
        "detail": "Unable to process your HR request."
    }

    assert (
        response.headers["Cache-Control"]
        == "no-store"
    )

    supervisor_class.assert_called_once()

    assert (
        supervisor_class.call_args.kwargs[
            "tool_backend"
        ] == ToolBackend.MCP
    )