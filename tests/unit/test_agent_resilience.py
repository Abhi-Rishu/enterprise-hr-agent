from unittest.mock import Mock, patch

import pytest

from backend.app.agents.base import BaseAgent

from backend.app.core.llm import LLMConfigurationError

from backend.app.core.llm_errors import (
    LLMErrorCategory,
    LLMFailure,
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
    LLMServiceError,
)


class FakeProviderError(RuntimeError):

    def __init__(self, code):

        super().__init__(
            "sensitive-provider-error-data"
        )

        self.code = code


def create_base_agent():

    return BaseAgent(
        agent_type=AgentType.EMPLOYEE,
        system_prompt="Test agent",
        tools=[],
    )


@pytest.mark.parametrize(
    "code,category",
    [
        (429, LLMErrorCategory.RATE_LIMIT),
        (503, LLMErrorCategory.UNAVAILABLE),
    ],
)
def test_specialist_provider_failure(
    code,
    category,
    caplog,
):

    llm = Mock()

    bound_llm = Mock()

    llm.bind_tools.return_value = bound_llm

    bound_llm.invoke.side_effect = (
        FakeProviderError(code)
    )

    with patch(
        "backend.app.agents.base.get_llm",
        return_value=llm,
    ):

        response = create_base_agent().run(
            "Show my profile."
        )

    assert response.status == AgentStatus.FAILED

    assert response.llm_failure is not None

    assert response.llm_failure.category == category

    assert response.llm_failure.status_code == code

    assert response.iterations == 1

    assert response.tools_used == []

    assert "llm_failure" not in response.model_dump()

    assert (
        "sensitive-provider-error-data"
        not in response.answer
    )

    assert (
        "sensitive-provider-error-data"
        not in caplog.text
    )

    bound_llm.invoke.assert_called_once()


def test_specialist_configuration_failure():

    with patch(
        "backend.app.agents.base.get_llm",
        side_effect=LLMConfigurationError(
            "Missing configuration"
        ),
    ):

        response = create_base_agent().run(
            "Show my profile."
        )

    assert response.status == AgentStatus.FAILED

    assert response.llm_failure is not None

    assert (
        response.llm_failure.category
        == LLMErrorCategory.CONFIGURATION
    )

    assert response.iterations == 0


def test_supervisor_classification_failure():

    failure = LLMFailure(
        category=LLMErrorCategory.RATE_LIMIT,
        status_code=429,
        provider_status="RESOURCE_EXHAUSTED",
    )

    error = LLMServiceError(
        "Provider request failed",
        failure=failure,
    )

    supervisor = SupervisorAgent(
        context=Mock()
    )

    with patch(
        "backend.app.graph.supervisor."
        "llm_service.generate_structured",
        side_effect=error,
    ):

        response = supervisor.run(
            "Show my profile."
        )

    assert response.status == SupervisorStatus.FAILED

    assert response.selected_agent is None

    assert response.agent_response is None

    assert response.llm_failure == failure

    assert "llm_failure" not in response.model_dump()


def test_supervisor_propagates_worker_failure():

    failure = LLMFailure(
        category=LLMErrorCategory.UNAVAILABLE,
        status_code=503,
    )

    worker = Mock()

    worker.run.return_value = AgentResponse(
        agent=AgentType.EMPLOYEE,
        status=AgentStatus.FAILED,
        answer="Unable to process your request.",
        llm_failure=failure,
    )

    worker_class = Mock(
        return_value=worker
    )

    classification = IntentClassification(
        agent=AgentType.EMPLOYEE,
        intent="Employee profile",
        confidence=0.99,
    )

    with patch.dict(
        AGENT_REGISTRY,
        {
            AgentType.EMPLOYEE: worker_class
        },
    ):

        supervisor = SupervisorAgent(
            context=Mock()
        )

        with patch(
            "backend.app.graph.supervisor."
            "llm_service.generate_structured",
            return_value=classification,
        ):

            response = supervisor.run(
                "Show my profile."
            )

    assert response.status == SupervisorStatus.FAILED

    assert response.selected_agent == AgentType.EMPLOYEE

    assert response.llm_failure == failure

    assert response.agent_response is not None

    assert (
        response.agent_response.llm_failure
        == failure
    )

    serialized = response.model_dump(
        mode="json"
    )

    assert "llm_failure" not in serialized

    assert (
        "llm_failure"
        not in serialized["agent_response"]
    )


def test_authorization_denial_is_not_llm_failure():

    worker = Mock()

    worker.run.return_value = AgentResponse(
        agent=AgentType.PAYROLL,
        status=AgentStatus.FAILED,
        answer=(
            "You are not authorized "
            "to access this information."
        ),
        tools_used=[
            ToolExecution(
                tool_name="get_employee_payroll",
                success=False,
                error_code="ACCESS_DENIED",
            )
        ],
    )

    worker_class = Mock(
        return_value=worker
    )

    classification = IntentClassification(
        agent=AgentType.PAYROLL,
        intent="Employee payroll",
        confidence=0.99,
    )

    with patch.dict(
        AGENT_REGISTRY,
        {
            AgentType.PAYROLL: worker_class
        },
    ):

        supervisor = SupervisorAgent(
            context=Mock()
        )

        with patch(
            "backend.app.graph.supervisor."
            "llm_service.generate_structured",
            return_value=classification,
        ):

            response = supervisor.run(
                "Show another employee's payroll."
            )

    assert response.status == SupervisorStatus.FAILED

    assert response.llm_failure is None

    assert response.agent_response is not None

    assert (
        response.agent_response
        .tools_used[0].error_code
        == "ACCESS_DENIED"
    )


def test_unexpected_graph_error():

    supervisor = SupervisorAgent(
        context=Mock()
    )

    supervisor.graph = Mock()

    supervisor.graph.invoke.side_effect = RuntimeError(
        "Unexpected internal graph failure"
    )

    response = supervisor.run(
        "Show my profile."
    )

    assert response.status == SupervisorStatus.FAILED

    assert response.llm_failure is None

    assert (
        "Unexpected internal graph failure"
        not in response.answer
    )
