
from unittest.mock import MagicMock, patch

import pytest

from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool

from backend.app.agents.base import BaseAgent
from backend.app.core.authorization import AuthorizationDenied
from backend.app.schemas.ai import AgentType
from backend.app.schemas.agent import AgentStatus


LLM_PATH = "backend.app.agents.base.get_llm"


@tool
def sample_tool(employee_id: int) -> dict:
    """Retrieve a sample employee record."""

    if employee_id <= 0:
        raise ValueError("Invalid employee ID")

    if employee_id == 999:
        raise AuthorizationDenied("Access denied")

    if employee_id == 500:
        raise RuntimeError("Internal database error")

    return {
        "employee_id": employee_id,
        "name": "Test Employee",
    }


@pytest.fixture
def agent():
    return BaseAgent(
        agent_type=AgentType.EMPLOYEE,
        system_prompt="You are an HR assistant.",
        tools=[sample_tool],
        max_iterations=3,
        max_tool_calls=4,
    )


@pytest.fixture
def mock_model():

    with patch(LLM_PATH) as mock_get_llm:

        model = MagicMock()
        bound_model = MagicMock()

        model.bind_tools.return_value = bound_model
        mock_get_llm.return_value = model

        yield bound_model


def make_tool_call(
    employee_id=101,
    name="sample_tool",
    call_id="call_1",
):

    return AIMessage(
        content="",
        tool_calls=[
            {
                "name": name,
                "args": {
                    "employee_id": employee_id,
                },
                "id": call_id,
                "type": "tool_call",
            }
        ],
    )


def test_direct_response(agent, mock_model):

    mock_model.invoke.return_value = AIMessage(
        content="How can I help you?"
    )

    result = agent.run("Hello")

    assert result.status == AgentStatus.SUCCESS
    assert result.answer == "How can I help you?"
    assert result.iterations == 1
    assert result.tools_used == []


def test_successful_tool_execution(agent, mock_model):

    mock_model.invoke.side_effect = [
        make_tool_call(),
        AIMessage(content="Employee 101: Test Employee"),
    ]

    result = agent.run("Show employee 101")

    assert result.status == AgentStatus.SUCCESS
    assert result.iterations == 2
    assert len(result.tools_used) == 1
    assert result.tools_used[0].success is True
    assert result.tools_used[0].tool_name == "sample_tool"


def test_tool_result_returned_to_model(agent, mock_model):

    mock_model.invoke.side_effect = [
        make_tool_call(),
        AIMessage(content="Employee found."),
    ]

    agent.run("Show employee 101")

    messages = mock_model.invoke.call_args_list[1].args[0]

    tool_messages = [
        message
        for message in messages
        if isinstance(message, ToolMessage)
    ]

    assert len(tool_messages) == 1
    assert tool_messages[0].tool_call_id == "call_1"
    assert "Test Employee" in tool_messages[0].content


def test_unknown_tool_rejected(agent, mock_model):

    mock_model.invoke.return_value = make_tool_call(
        name="delete_employee"
    )

    result = agent.run("Delete employee 101")

    assert result.status == AgentStatus.FAILED
    assert result.tools_used[0].error_code == "UNKNOWN_TOOL"
    assert mock_model.invoke.call_count == 1


def test_unauthorized_access(agent, mock_model):

    mock_model.invoke.return_value = make_tool_call(
        employee_id=999
    )

    result = agent.run("Show employee 999")

    assert result.status == AgentStatus.FAILED
    assert result.tools_used[0].error_code == "ACCESS_DENIED"
    assert "not authorized" in result.answer
    assert mock_model.invoke.call_count == 1


def test_invalid_tool_arguments(agent, mock_model):

    mock_model.invoke.return_value = make_tool_call(
        employee_id=-1
    )

    result = agent.run("Show employee -1")

    assert result.status == AgentStatus.FAILED
    assert result.tools_used[0].error_code == (
        "INVALID_ARGUMENTS"
    )


def test_internal_error_is_sanitized(agent, mock_model):

    mock_model.invoke.return_value = make_tool_call(
        employee_id=500
    )

    result = agent.run("Show employee 500")

    assert result.status == AgentStatus.FAILED
    assert result.tools_used[0].error_code == "TOOL_ERROR"
    assert "Internal database error" not in result.answer


def test_iteration_limit(agent, mock_model):

    mock_model.invoke.side_effect = [
        make_tool_call(call_id=f"call_{i}")
        for i in range(3)
    ]

    result = agent.run("Keep retrieving employee 101")

    assert result.status == AgentStatus.LIMIT_REACHED
    assert result.iterations == 3
    assert len(result.tools_used) == 3


def test_tool_call_limit(agent, mock_model):

    mock_model.invoke.return_value = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "sample_tool",
                "args": {"employee_id": i + 1},
                "id": f"call_{i}",
                "type": "tool_call",
            }
            for i in range(5)
        ],
    )

    result = agent.run("Retrieve five employees")

    assert result.status == AgentStatus.LIMIT_REACHED
    assert result.tools_used == []


def test_token_usage_aggregation(agent, mock_model):

    first_response = make_tool_call()

    first_response.usage_metadata = {
        "input_tokens": 100,
        "output_tokens": 20,
        "total_tokens": 120,
    }

    second_response = AIMessage(
        content="Employee found.",
        usage_metadata={
            "input_tokens": 150,
            "output_tokens": 30,
            "total_tokens": 180,
        },
    )

    mock_model.invoke.side_effect = [
        first_response,
        second_response,
    ]

    result = agent.run("Show employee 101")

    assert result.usage.input_tokens == 250
    assert result.usage.output_tokens == 50
    assert result.usage.total_tokens == 300


@pytest.mark.parametrize(
    "query",
    ["", "   ", "a" * 4001],
)
def test_invalid_query(agent, mock_model, query):

    result = agent.run(query)

    assert result.status == AgentStatus.FAILED
    assert result.iterations == 0
    mock_model.invoke.assert_not_called()


def test_llm_failure(agent, mock_model):

    mock_model.invoke.side_effect = RuntimeError(
        "Provider unavailable"
    )

    result = agent.run("Show my profile")

    assert result.status == AgentStatus.FAILED
    assert "Provider unavailable" not in result.answer


def test_empty_model_response(agent, mock_model):

    mock_model.invoke.return_value = AIMessage(
        content=""
    )

    result = agent.run("Show my profile")

    assert result.status == AgentStatus.FAILED
    assert result.answer == "The AI returned no answer."
