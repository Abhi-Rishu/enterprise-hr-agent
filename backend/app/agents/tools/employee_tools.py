
from langchain_core.tools import BaseTool, tool

from backend.app.agents.context import AgentContext
from backend.app.schemas.employee import (
    EmployeeDirectoryQuery,
)
from backend.app.services.employee_service import (
    EmployeeService,
)


def build_employee_tools(
    context: AgentContext,
) -> list[BaseTool]:
    """
    Build employee tools bound to a trusted
    authenticated request context.
    """

    @tool
    def get_my_profile() -> dict:
        """Retrieve the authenticated employee's profile."""

        result = EmployeeService.get_my_profile(
            db=context.db,
            principal=context.principal,
        )

        return result.model_dump(mode="json")

    @tool
    def get_employee_profile(employee_id: int) -> dict:
        """Retrieve an employee profile by numeric ID."""

        if employee_id <= 0:
            raise ValueError(
                "Employee ID must be positive."
            )

        result = EmployeeService.get_profile(
            db=context.db,
            principal=context.principal,
            employee_id=employee_id,
        )

        return result.model_dump(mode="json")

    @tool
    def search_employees(
        query: str | None = None,
        department_id: int | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> dict:
        """
        Search the employee directory by keyword
        or department with pagination.
        """

        filters = EmployeeDirectoryQuery(
            q=query,
            department_id=department_id,
            limit=limit,
            offset=offset,
        )

        result = EmployeeService.search_employees(
            db=context.db,
            principal=context.principal,
            filters=filters,
        )

        return result.model_dump(mode="json")

    @tool
    def get_department_summary() -> list[dict]:
        """Retrieve employee counts grouped by department."""

        results = EmployeeService.get_department_summary(
            db=context.db,
            principal=context.principal,
        )

        return [
            result.model_dump(mode="json")
            for result in results
        ]

    return [
        get_my_profile,
        get_employee_profile,
        search_employees,
        get_department_summary,
    ]
