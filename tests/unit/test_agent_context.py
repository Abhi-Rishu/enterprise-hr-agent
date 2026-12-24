
from dataclasses import FrozenInstanceError
from unittest.mock import MagicMock

import pytest
from sqlalchemy.orm import Session

from backend.app.agents.context import AgentContext
from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)


@pytest.fixture
def principal():
    return AuthenticatedPrincipal(
        user_id=1,
        email="employee@workforceiq.com",
        role="employee",
        employee_id=101,
        permissions=frozenset({
            "employee:read:self"
        }),
    )


@pytest.fixture
def context(principal):
    return AgentContext(
        db=MagicMock(spec=Session),
        principal=principal,
    )


def test_agent_context_creation(context, principal):

    assert context.principal is principal
    assert context.db is not None


def test_agent_context_employee_id(context):

    assert context.employee_id == 101


def test_agent_context_is_immutable(context):

    with pytest.raises(FrozenInstanceError):
        context.principal = None


def test_agent_context_without_employee_profile():

    principal = AuthenticatedPrincipal(
        user_id=2,
        email="admin@workforceiq.com",
        role="admin",
        employee_id=None,
        permissions=frozenset({
            "employee:read:all"
        }),
    )

    context = AgentContext(
        db=MagicMock(spec=Session),
        principal=principal,
    )

    assert context.employee_id is None


def test_agent_context_is_request_specific(principal):

    first = AgentContext(
        db=MagicMock(spec=Session),
        principal=principal,
    )

    second = AgentContext(
        db=MagicMock(spec=Session),
        principal=principal,
    )

    assert first is not second
    assert first.db is not second.db
