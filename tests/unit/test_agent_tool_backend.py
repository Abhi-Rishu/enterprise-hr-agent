from unittest.mock import Mock

import pytest

from langchain_core.tools import tool

import backend.app.agents.employee_agent as employee_module
import backend.app.agents.attendance_agent as attendance_module
import backend.app.agents.payroll_agent as payroll_module
import backend.app.agents.leave_agent as leave_module
import backend.app.agents.tool_provider as provider_module
import backend.app.graph.supervisor as supervisor_module

from backend.app.agents.tool_provider import ToolBackend
from backend.app.graph.supervisor import SupervisorAgent
from backend.app.schemas.ai import AgentType
from backend.app.schemas.agent import (
    AgentResponse,
    AgentStatus,
)


@tool
def sample_tool() -> dict:
    """Return synthetic test information."""

    return {"success": True}


AGENT_CASES = [
    (
        employee_module,
        employee_module.EmployeeAgent,
        AgentType.EMPLOYEE,
        "build_employee_tools",
    ),
    (
        attendance_module,
        attendance_module.AttendanceAgent,
        AgentType.ATTENDANCE,
        "build_attendance_tools",
    ),
    (
        payroll_module,
        payroll_module.PayrollAgent,
        AgentType.PAYROLL,
        "build_payroll_tools",
    ),
    (
        leave_module,
        leave_module.LeaveAgent,
        AgentType.LEAVE,
        "build_leave_tools",
    ),
]


@pytest.fixture
def context():

    context = Mock()

    context.principal = Mock()

    return context


@pytest.mark.parametrize(
    "module,agent_class,agent_type,builder_name",
    AGENT_CASES,
)
def test_direct_backend(
    monkeypatch,
    context,
    module,
    agent_class,
    agent_type,
    builder_name,
):

    direct_builder = Mock(
        return_value=[sample_tool]
    )

    mcp_builder = Mock()

    monkeypatch.setattr(
        module,
        builder_name,
        direct_builder,
    )

    monkeypatch.setattr(
        provider_module,
        "build_mcp_tools",
        mcp_builder,
    )

    agent = agent_class(context)

    assert agent.agent_type == agent_type

    assert "sample_tool" in agent.tools

    direct_builder.assert_called_once_with(
        context
    )

    mcp_builder.assert_not_called()


@pytest.mark.parametrize(
    "module,agent_class,agent_type,builder_name",
    AGENT_CASES,
)
def test_mcp_backend(
    monkeypatch,
    context,
    module,
    agent_class,
    agent_type,
    builder_name,
):

    direct_builder = Mock()

    mcp_builder = Mock(
        return_value=[sample_tool]
    )

    monkeypatch.setattr(
        module,
        builder_name,
        direct_builder,
    )

    monkeypatch.setattr(
        provider_module,
        "build_mcp_tools",
        mcp_builder,
    )

    agent = agent_class(
        context,
        tool_backend=ToolBackend.MCP,
    )

    assert agent.agent_type == agent_type

    assert "sample_tool" in agent.tools

    assert (
        "MCP tool execution rules"
        in agent.system_prompt
    )

    mcp_builder.assert_called_once_with(
        principal=context.principal,
        agent_type=agent_type,
    )

    direct_builder.assert_not_called()

    if agent_type == AgentType.LEAVE:

        assert (
            "get_organization_leave_summary"
            not in agent.system_prompt
        )

        assert (
            "get_organization_leave"
            in agent.system_prompt
        )


def test_invalid_tool_backend(context):

    with pytest.raises(ValueError):

        employee_module.EmployeeAgent(
            context,
            tool_backend="invalid",
        )


def test_mcp_failure_does_not_fallback(
    monkeypatch,
    context,
):

    direct_builder = Mock()

    mcp_builder = Mock(
        side_effect=RuntimeError(
            "MCP unavailable"
        )
    )

    monkeypatch.setattr(
        employee_module,
        "build_employee_tools",
        direct_builder,
    )

    monkeypatch.setattr(
        provider_module,
        "build_mcp_tools",
        mcp_builder,
    )

    with pytest.raises(RuntimeError):

        employee_module.EmployeeAgent(
            context,
            tool_backend=ToolBackend.MCP,
        )

    direct_builder.assert_not_called()


def test_empty_mcp_tools(
    monkeypatch,
    context,
):

    monkeypatch.setattr(
        provider_module,
        "build_mcp_tools",
        Mock(return_value=[]),
    )

    with pytest.raises(
        RuntimeError,
        match="No MCP tools",
    ):

        employee_module.EmployeeAgent(
            context,
            tool_backend=ToolBackend.MCP,
        )


@pytest.mark.parametrize(
    "tool_backend",
    [
        ToolBackend.DIRECT,
        ToolBackend.MCP,
    ],
)
def test_supervisor_passes_tool_backend(
    monkeypatch,
    context,
    tool_backend,
):

    supervisor = SupervisorAgent(
        context=context,
        tool_backend=tool_backend,
    )

    worker_agent = Mock()

    worker_agent.run.return_value = (
        AgentResponse(
            agent=AgentType.EMPLOYEE,
            status=AgentStatus.SUCCESS,
            answer="Synthetic employee response.",
        )
    )

    agent_class = Mock(
        return_value=worker_agent
    )

    monkeypatch.setitem(
        supervisor_module.AGENT_REGISTRY,
        AgentType.EMPLOYEE,
        agent_class,
    )

    worker = supervisor._create_worker_node(
        AgentType.EMPLOYEE
    )

    result = worker({
        "query": "Show my employee profile."
    })

    if tool_backend == ToolBackend.DIRECT:

        agent_class.assert_called_once_with(
            context
        )

    else:

        agent_class.assert_called_once_with(
            context,
            tool_backend=ToolBackend.MCP,
        )

    worker_agent.run.assert_called_once_with(
        "Show my employee profile."
    )

    assert (
        result["response"].selected_agent
        == AgentType.EMPLOYEE
    )