from sqlalchemy import select

from backend.app.core.authorization import (
    AuthorizationDenied,
)

from backend.app.db.session import SessionLocal

from backend.app.mcp_integration.adapter import (
    build_mcp_tools,
)

from backend.app.models import Employee

from backend.app.schemas.ai import AgentType

from scripts.test_employee_agent import (
    load_demo_principal,
)


def main():

    print("=" * 70)

    print("WorkforceIQ AI - MCP LangChain Adapter Test")

    print("=" * 70)

    with SessionLocal() as db:

        employee = load_demo_principal(
            db,
            "employee",
        )

        hr_manager = load_demo_principal(
            db,
            "hr_manager",
        )

        assert employee.employee_id is not None

        other_employee_id = db.scalar(
            select(Employee.id)
            .where(
                Employee.id != employee.employee_id
            )
            .order_by(Employee.id)
            .limit(1)
        )

        assert other_employee_id is not None

    # TEST 1: Dynamic LangChain tool discovery

    print(
        "\nTEST 1: Dynamic LangChain Tool Discovery"
    )

    tools = build_mcp_tools(
        principal=employee,
        agent_type=AgentType.EMPLOYEE,
    )

    employee_tools = {
        tool.name: tool
        for tool in tools
    }

    assert set(employee_tools) == {
        "get_my_profile",
        "get_employee_profile",
        "search_employees",
        "get_department_summary",
    }

    for tool in employee_tools.values():

        print(f"  - {tool.name}")

    print("TEST PASSED")

    # TEST 2: Execute genuine MCP-backed tool

    print(
        "\nTEST 2: MCP-backed Employee Profile"
    )

    result = employee_tools[
        "get_my_profile"
    ].invoke({})

    assert (
        result["employee_id"]
        == employee.employee_id
    )

    print(
        f"Employee ID: "
        f"{result['employee_id']}"
    )

    print("TEST PASSED")

    # TEST 3: Unauthorized employee profile

    print(
        "\nTEST 3: MCP Authorization Protection"
    )

    try:

        employee_tools[
            "get_employee_profile"
        ].invoke({
            "employee_id": other_employee_id
        })

    except AuthorizationDenied:

        print("Backend access denial verified.")

    else:

        raise AssertionError(
            "Unauthorized employee access was not denied."
        )

    print("TEST PASSED")

    # TEST 4: HR directory through MCP

    print(
        "\nTEST 4: HR Directory Search via MCP"
    )

    hr_tools = {
        tool.name: tool

        for tool in build_mcp_tools(
            principal=hr_manager,
            agent_type=AgentType.EMPLOYEE,
        )
    }

    result = hr_tools[
        "search_employees"
    ].invoke({
        "filters": {

            "limit": 5,

            "offset": 0,
        }
    })

    assert len(result["items"]) == 5

    assert result["limit"] == 5

    print(
        f"Employees returned: "
        f"{len(result['items'])}"
    )

    print("TEST PASSED")

    print("\n" + "=" * 70)

    print("MCP ADAPTER TEST SUMMARY")

    print("=" * 70)

    print("Scenarios completed: 4")

    print("Gemini API calls: 0")

    print(
        "\nAll MCP Adapter checks passed."
    )


if __name__ == "__main__":

    main()