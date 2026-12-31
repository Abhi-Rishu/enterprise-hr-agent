import asyncio

from mcp import Client

from sqlalchemy import select

from backend.app.db.session import SessionLocal

from backend.app.mcp_integration.hr_server import (
    create_hr_mcp_server,
)

from backend.app.models import Employee

from scripts.test_employee_agent import (
    load_demo_principal,
)

from scripts.test_mcp_payroll_leave import (
    verify_tool,
)


async def main():

    print("=" * 70)

    print("WorkforceIQ AI - Employee MCP Tests")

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

        admin = load_demo_principal(
            db,
            "admin",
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

    employee_server = create_hr_mcp_server(
        principal=employee
    )

    hr_server = create_hr_mcp_server(
        principal=hr_manager
    )

    admin_server = create_hr_mcp_server(
        principal=admin
    )

    completed = 0

    async with asyncio.timeout(120):

        async with Client(employee_server) as client:

            # TEST 1: Complete tool discovery

            tools = await client.list_tools()

            registered_names = {
                tool.name
                for tool in tools.tools
            }

            assert len(registered_names) == 19

            assert {
                "get_my_profile",
                "get_employee_profile",
                "search_employees",
                "get_department_summary",
            }.issubset(registered_names)

            print(
                f"\nRegistered MCP tools: "
                f"{len(registered_names)}"
            )

            completed += 1

            # TEST 2: Personal profile

            result = await verify_tool(
                client,
                "TEST 2: Employee Personal Profile",
                "get_my_profile",
                {},
                True,
            )

            assert (
                result["data"]["employee_id"]
                == employee.employee_id
            )

            completed += 1

            # TEST 3: Explicit own profile

            result = await verify_tool(
                client,
                "TEST 3: Own Employee ID Access",
                "get_employee_profile",
                {
                    "employee_id": employee.employee_id
                },
                True,
            )

            assert (
                result["data"]["employee_id"]
                == employee.employee_id
            )

            completed += 1

            # TEST 4: Unauthorized colleague profile

            await verify_tool(
                client,
                "TEST 4: Unauthorized Profile Access",
                "get_employee_profile",
                {
                    "employee_id": other_employee_id
                },
                False,
            )

            completed += 1

            # TEST 5: Unauthorized employee directory

            await verify_tool(
                client,
                "TEST 5: Unauthorized Directory Access",
                "search_employees",
                {
                    "filters": {
                        "limit": 5,
                        "offset": 0,
                    }
                },
                False,
            )

            completed += 1

            # TEST 6: Unauthorized department summary

            await verify_tool(
                client,
                "TEST 6: Unauthorized Department Summary",
                "get_department_summary",
                {},
                False,
            )

            completed += 1

        async with Client(hr_server) as client:

            # TEST 7: Authorized employee profile

            result = await verify_tool(
                client,
                "TEST 7: HR Employee Profile",
                "get_employee_profile",
                {
                    "employee_id": other_employee_id
                },
                True,
            )

            assert (
                result["data"]["employee_id"]
                == other_employee_id
            )

            completed += 1

            # TEST 8: Authorized employee directory

            result = await verify_tool(
                client,
                "TEST 8: HR Employee Directory",
                "search_employees",
                {
                    "filters": {
                        "limit": 5,
                        "offset": 0,
                    }
                },
                True,
            )

            assert len(
                result["data"]["items"]
            ) == 5

            assert result["data"]["limit"] == 5

            assert result["data"]["offset"] == 0

            completed += 1

        async with Client(admin_server) as client:

            # TEST 9: Administrator department summary

            result = await verify_tool(
                client,
                "TEST 9: Admin Department Summary",
                "get_department_summary",
                {},
                True,
            )

            departments = result["data"]["items"]

            total_employees = sum(
                item["employee_count"]
                for item in departments
            )

            assert total_employees == 1000

            print(
                f"Total employees: "
                f"{total_employees}"
            )

            print(
                f"Total departments: "
                f"{len(departments)}"
            )

            completed += 1

    print("\n" + "=" * 70)

    print("EMPLOYEE MCP TEST SUMMARY")

    print("=" * 70)

    print(f"Scenarios completed: {completed}")

    print("Registered HR MCP tools: 19")

    print("Gemini API calls: 0")

    print(
        "\nAll Employee MCP checks passed."
    )


if __name__ == "__main__":

    asyncio.run(main())