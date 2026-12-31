import asyncio

from mcp import Client

from sqlalchemy import func, select

from backend.app.db.session import SessionLocal

from backend.app.mcp_integration.hr_server import (
    create_hr_mcp_server,
)

from backend.app.models import (
    Attendance,
    Employee,
)

from scripts.test_employee_agent import (
    load_demo_principal,
)


async def call_mcp_tool(
    client,
    tool_name,
    arguments,
):

    print(f"\nTool: {tool_name}")

    result = await client.call_tool(
        tool_name,
        arguments=arguments,
    )

    assert not result.is_error, (
        "Unexpected MCP protocol or tool execution error."
    )

    data = result.structured_content

    assert isinstance(data, dict)

    print(f"Success: {data['success']}")

    print(f"Error code: {data['error_code']}")

    return data


async def main():

    print("=" * 70)
    print("WorkforceIQ AI - Secure MCP Attendance Test")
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

        attendance_date = db.scalar(
            select(
                func.max(Attendance.work_date)
            )
            .where(
                Attendance.employee_id
                == employee.employee_id
            )
        )

        assert other_employee_id is not None

        assert attendance_date is not None

    period = {
        "start_date": attendance_date.isoformat(),
        "end_date": attendance_date.isoformat(),
    }

    employee_server = create_hr_mcp_server(
        principal=employee
    )

    hr_server = create_hr_mcp_server(
        principal=hr_manager
    )

    async with asyncio.timeout(60):

        async with Client(employee_server) as client:

            # TEST 1: Tool discovery

            print("\nTEST 1: MCP Tool Discovery")

            tools_result = await client.list_tools()

            tool_names = {
                tool.name
                for tool in tools_result.tools
            }

            assert tool_names >= {
                "get_my_attendance",
                "get_employee_attendance",
                "get_organization_attendance",
                "get_department_attendance",
            }

            print("Registered tools:", tool_names)

            print("TEST PASSED")

            # TEST 2: Personal attendance

            print(
                "\nTEST 2: Employee Personal Attendance"
            )

            result = await call_mcp_tool(
                client,
                "get_my_attendance",
                {
                    "period": period
                },
            )

            assert result["success"] is True

            assert (
                result["data"]["employee_id"]
                == employee.employee_id
            )

            assert (
                result["data"]["summary"]["data_available"]
                is True
            )

            print("TEST PASSED")

            # TEST 3: Explicit own employee ID

            print(
                "\nTEST 3: Employee Own ID Access"
            )

            result = await call_mcp_tool(
                client,
                "get_employee_attendance",
                {
                    "request": {
                        "employee_id": employee.employee_id,
                        **period,
                    }
                },
            )

            assert result["success"] is True

            assert (
                result["data"]["employee_id"]
                == employee.employee_id
            )

            print("TEST PASSED")

            # TEST 4: Unauthorized colleague access

            print(
                "\nTEST 4: Unauthorized Employee Access"
            )

            result = await call_mcp_tool(
                client,
                "get_employee_attendance",
                {
                    "request": {
                        "employee_id": other_employee_id,
                        **period,
                    }
                },
            )

            assert result["success"] is False

            assert (
                result["error_code"]
                == "ACCESS_DENIED"
            )

            assert result["data"] is None

            print("Authorization protection verified.")

            print("TEST PASSED")

            # TEST 5: Unauthorized organization access

            print(
                "\nTEST 5: Employee Organization Access"
            )

            result = await call_mcp_tool(
                client,
                "get_organization_attendance",
                {
                    "period": period
                },
            )

            assert result["success"] is False

            assert (
                result["error_code"]
                == "ACCESS_DENIED"
            )

            assert result["data"] is None

            print("Organization access protection verified.")

            print("TEST PASSED")

        async with Client(hr_server) as client:

            # TEST 6: HR employee attendance

            print(
                "\nTEST 6: HR Employee Attendance"
            )

            result = await call_mcp_tool(
                client,
                "get_employee_attendance",
                {
                    "request": {
                        "employee_id": other_employee_id,
                        **period,
                    }
                },
            )

            assert result["success"] is True

            assert (
                result["data"]["employee_id"]
                == other_employee_id
            )

            print("TEST PASSED")

            # TEST 7: HR organization attendance

            print(
                "\nTEST 7: HR Organization Attendance"
            )

            result = await call_mcp_tool(
                client,
                "get_organization_attendance",
                {
                    "period": period
                },
            )

            assert result["success"] is True

            assert (
                result["data"]["data_available"]
                is True
            )

            print("Organization summary retrieved.")

            print("TEST PASSED")

    print("\n" + "=" * 70)
    print("SECURE MCP ATTENDANCE TEST SUMMARY")
    print("=" * 70)

    print("Scenarios completed: 7")

    print("Authorization checks: Passed")

    print("Gemini API calls: 0")

    print(
        "\nAll secure MCP attendance checks passed."
    )


if __name__ == "__main__":

    asyncio.run(main())