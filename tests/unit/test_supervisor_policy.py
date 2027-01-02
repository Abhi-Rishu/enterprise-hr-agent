from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from backend.app.agents.tool_provider import (
    ToolBackend,
)

from backend.app.graph.supervisor import (
    AGENT_REGISTRY,
    SupervisorAgent,
)

from backend.app.schemas.ai import (
    AgentType,
    IntentClassification,
)

from backend.app.schemas.agent import (
    AgentResponse,
    AgentStatus,
    ToolExecution,
)

from backend.app.schemas.supervisor import (
    SupervisorStatus,
)

from backend.app.services.llm_service import (
    llm_service,
)


POLICY_QUERY = (
    "What is the company work-from-home policy?"
)


@pytest.fixture
def context():

    return SimpleNamespace(
        db=Mock(),

        principal=Mock(),
    )


@pytest.fixture
def policy_classification(
    monkeypatch,
):

    classification = IntentClassification(
        agent=AgentType.HR_POLICY,

        intent="Retrieve remote working policy",

        confidence=0.98,

        requires_clarification=False,

        clarification_question=None,
    )

    mocked_classification = Mock(
        return_value=classification,
    )

    monkeypatch.setattr(
        llm_service,

        "generate_structured",

        mocked_classification,
    )

    return mocked_classification


def test_policy_routing_direct_mode(
    monkeypatch,
    context,
    policy_classification,
):

    worker = Mock()

    worker.run.return_value = AgentResponse(
        agent=AgentType.HR_POLICY,

        status=AgentStatus.SUCCESS,

        answer=(
            "Employees may work remotely with "
            "manager approval.\n\n"
            "[Source 1]"
        ),
    )

    worker_class = Mock(
        return_value=worker,
    )

    monkeypatch.setitem(
        AGENT_REGISTRY,

        AgentType.HR_POLICY,

        worker_class,
    )

    supervisor = SupervisorAgent(
        context,

        tool_backend=ToolBackend.DIRECT,
    )

    response = supervisor.run(
        POLICY_QUERY
    )

    assert (
        response.status
        == SupervisorStatus.SUCCESS
    )

    assert (
        response.selected_agent
        == AgentType.HR_POLICY
    )

    assert "[Source 1]" in response.answer

    assert response.agent_response is not None

    worker_class.assert_called_once_with(
        context
    )

    worker.run.assert_called_once_with(
        POLICY_QUERY
    )

    policy_classification.assert_called_once()


def test_policy_routing_mcp_mode(
    monkeypatch,
    context,
    policy_classification,
):

    worker = Mock()

    worker.run.return_value = AgentResponse(
        agent=AgentType.HR_POLICY,

        status=AgentStatus.SUCCESS,

        answer=(
            "Remote working policy.\n\n"
            "[Source 1]"
        ),
    )

    worker_class = Mock(
        return_value=worker,
    )

    monkeypatch.setitem(
        AGENT_REGISTRY,

        AgentType.HR_POLICY,

        worker_class,
    )

    supervisor = SupervisorAgent(
        context,

        tool_backend=ToolBackend.MCP,
    )

    response = supervisor.run(
        POLICY_QUERY
    )

    assert (
        response.status
        == SupervisorStatus.SUCCESS
    )

    assert (
        response.selected_agent
        == AgentType.HR_POLICY
    )

    assert "[Source 1]" in response.answer

    assert response.agent_response is not None

    worker_class.assert_called_once_with(
        context,

        tool_backend=ToolBackend.MCP,
    )

    worker.run.assert_called_once_with(
        POLICY_QUERY
    )


def test_policy_access_denial_preserved(
    monkeypatch,
    context,
    policy_classification,
):

    worker = Mock()

    worker.run.return_value = AgentResponse(
        agent=AgentType.HR_POLICY,

        status=AgentStatus.FAILED,

        answer=(
            "You are not authorized "
            "to access this information."
        ),

        tools_used=[
            ToolExecution(
                tool_name="search_hr_policies",

                success=False,

                error_code="ACCESS_DENIED",
            )
        ],
    )

    worker_class = Mock(
        return_value=worker,
    )

    monkeypatch.setitem(
        AGENT_REGISTRY,

        AgentType.HR_POLICY,

        worker_class,
    )

    supervisor = SupervisorAgent(
        context,

        tool_backend=ToolBackend.DIRECT,
    )

    response = supervisor.run(
        "Show restricted HR policy information."
    )

    assert (
        response.status
        == SupervisorStatus.FAILED
    )

    assert (
        response.selected_agent
        == AgentType.HR_POLICY
    )

    assert (
        response.agent_response
        is not None
    )

    assert (
        response.agent_response.tools_used[0].error_code
        == "ACCESS_DENIED"
    )

    worker.run.assert_called_once()