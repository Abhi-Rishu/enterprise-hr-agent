import json
import logging

from langchain_core.messages import (
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.tools import BaseTool
from pydantic import ValidationError

from backend.app.core.authorization import (
    AuthorizationDenied,
)
from backend.app.core.llm import get_llm
from backend.app.core.llm_errors import (
    LLMFailure,
    classify_llm_error,
)
from backend.app.schemas.ai import (
    AgentType,
    TokenUsage,
)
from backend.app.schemas.agent import (
    AgentResponse,
    AgentStatus,
    ToolExecution,
)
from backend.app.services.llm_service import LLMService


logger = logging.getLogger(__name__)


class BaseAgent:

    def __init__(
        self,
        agent_type: AgentType,
        system_prompt: str,
        tools: list[BaseTool],
        max_iterations: int = 5,
        max_tool_calls: int = 8,
    ):

        if max_iterations < 1:
            raise ValueError(
                "max_iterations must be positive."
            )

        if max_tool_calls < 1:
            raise ValueError(
                "max_tool_calls must be positive."
            )

        self.agent_type = agent_type
        self.system_prompt = system_prompt
        self.max_iterations = max_iterations
        self.max_tool_calls = max_tool_calls

        self.tools = {
            item.name: item
            for item in tools
        }

        if len(self.tools) != len(tools):
            raise ValueError(
                "Duplicate tool names are not allowed."
            )

    def _execute_tool(
        self,
        tool_name: str,
        arguments: dict,
    ) -> tuple[dict, ToolExecution]:

        selected_tool = self.tools.get(tool_name)

        if selected_tool is None:

            return (
                {
                    "error": "Unknown tool."
                },
                ToolExecution(
                    tool_name=tool_name,
                    success=False,
                    error_code="UNKNOWN_TOOL",
                ),
            )

        try:

            result = selected_tool.invoke(arguments)

            return (
                {"data": result},
                ToolExecution(
                    tool_name=tool_name,
                    success=True,
                ),
            )

        except AuthorizationDenied:

            return (
                {
                    "error": (
                        "You are not authorized "
                        "to access this information."
                    )
                },
                ToolExecution(
                    tool_name=tool_name,
                    success=False,
                    error_code="ACCESS_DENIED",
                ),
            )

        except (ValidationError, ValueError):

            return (
                {
                    "error": "Invalid tool arguments."
                },
                ToolExecution(
                    tool_name=tool_name,
                    success=False,
                    error_code="INVALID_ARGUMENTS",
                ),
            )

        except Exception as exc:

            logger.error(
                "Agent tool execution failed: %s",
                type(exc).__name__,
            )

            return (
                {
                    "error": (
                        "Unable to retrieve the "
                        "requested information."
                    )
                },
                ToolExecution(
                    tool_name=tool_name,
                    success=False,
                    error_code="TOOL_ERROR",
                ),
            )

    def run(
        self,
        query: str,
    ) -> AgentResponse:

        query = query.strip()

        if not query or len(query) > 4000:

            return AgentResponse(
                agent=self.agent_type,
                status=AgentStatus.FAILED,
                answer=(
                    "Please provide a valid question "
                    "of up to 4000 characters."
                ),
            )

        messages = [
            SystemMessage(
                content=self.system_prompt
            ),
            HumanMessage(
                content=query
            ),
        ]

        executions: list[ToolExecution] = []

        usage = TokenUsage()

        iterations = 0

        def build_response(
            status: AgentStatus,
            answer: str,
            llm_failure: LLMFailure | None = None,
        ) -> AgentResponse:

            return AgentResponse(
                agent=self.agent_type,
                status=status,
                answer=answer,
                tools_used=executions,
                iterations=iterations,
                usage=usage,
                llm_failure=llm_failure,
            )

        def build_llm_failure_response(
            exception: Exception,
        ) -> AgentResponse:

            failure = classify_llm_error(exception)

            logger.error(
                "Agent LLM operation failed | "
                "agent=%s | "
                "category=%s | "
                "exception_type=%s | "
                "status_code=%s | "
                "potentially_retryable=%s",
                self.agent_type.value,
                failure.category.value,
                type(exception).__name__,
                failure.status_code,
                failure.potentially_retryable,
            )

            return build_response(
                status=AgentStatus.FAILED,
                answer="Unable to process your request.",
                llm_failure=failure,
            )

        try:

            try:

                llm = get_llm()

                bound_llm = llm.bind_tools(
                    list(self.tools.values())
                )

            except Exception as exc:

                return build_llm_failure_response(
                    exc
                )

            for _ in range(self.max_iterations):

                iterations += 1

                try:

                    response = bound_llm.invoke(
                        messages
                    )

                except Exception as exc:

                    return build_llm_failure_response(
                        exc
                    )

                metadata = (
                    response.usage_metadata or {}
                )

                usage.input_tokens += metadata.get(
                    "input_tokens", 0
                )

                usage.output_tokens += metadata.get(
                    "output_tokens", 0
                )

                usage.total_tokens += metadata.get(
                    "total_tokens", 0
                )

                messages.append(response)

                tool_calls = response.tool_calls or []

                if response.invalid_tool_calls:

                    return build_response(
                        AgentStatus.FAILED,
                        "The AI generated an invalid tool request.",
                    )

                if not tool_calls:

                    answer = LLMService.extract_text(
                        response
                    )

                    if not answer:

                        return build_response(
                            AgentStatus.FAILED,
                            "The AI returned no answer.",
                        )

                    return build_response(
                        AgentStatus.SUCCESS,
                        answer,
                    )

                if (
                    len(executions) + len(tool_calls)
                    > self.max_tool_calls
                ):

                    return build_response(
                        AgentStatus.LIMIT_REACHED,
                        "The tool execution limit was reached.",
                    )

                for tool_call in tool_calls:

                    tool_name = tool_call["name"]

                    arguments = tool_call["args"]

                    tool_call_id = tool_call.get("id")

                    if not tool_call_id:

                        return build_response(
                            AgentStatus.FAILED,
                            "The AI generated an invalid tool request.",
                        )

                    result, execution = (
                        self._execute_tool(
                            tool_name,
                            arguments,
                        )
                    )

                    executions.append(execution)

                    messages.append(
                        ToolMessage(
                            content=json.dumps(
                                result,
                                default=str,
                            ),
                            tool_call_id=tool_call_id,
                            name=tool_name,
                        )
                    )

                    if not execution.success:

                        return build_response(
                            AgentStatus.FAILED,
                            result["error"],
                        )

            return build_response(
                AgentStatus.LIMIT_REACHED,
                (
                    "The agent reached its execution limit. "
                    "Please try a more specific question."
                ),
            )

        except Exception as exc:

            logger.error(
                "Agent execution failed: %s",
                type(exc).__name__,
            )

            return build_response(
                AgentStatus.FAILED,
                "Unable to process your request.",
            )