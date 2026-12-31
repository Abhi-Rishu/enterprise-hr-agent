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
    LeaveBalance,
    Payroll,
)

from scripts.test_employee_agent import (
    load_demo_principal,
)

from scripts.test_mcp_attendance import (
    call_mcp_tool,
)


async def verify_tool(
    client,
    title,
    tool_name,
    arguments,
    expected_success,
):

    print("\n" + "=" * 70)

    print(title)

    result = await call_mcp_tool(
        client,
        tool_name,
        arguments,
    )

    assert (
        result["success"] is expected_success
    )

    if expected_success:

        assert result["data"] is not None

        assert result["error_code"] is None

    else:

        assert (
            result["error_code"]
            == "ACCESS_DENIED"
        )

        assert result["data"] is None

    print("TEST PASSED")

    return result


async def main():

    print("=" * 70)
    print("WorkforceIQ AI - Payroll and Leave MCP Tests")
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

        payroll_month = db.scalar(
            select(
                func.max(Payroll.payroll_month)
            )
            .where(
                Payroll.employee_id
                == employee.employee_id
            )
        )

        leave_year = db.scalar(
            select(
                func.max(LeaveBalance.leave_year)
            )
            .where(
                LeaveBalance.employee_id
                == employee.employee_id
            )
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

    assert payroll_month is not None

    assert leave_year is not None

    assert attendance_date is not None

    payroll_filters = {
        "start_month": payroll_month.isoformat(),
        "end_month": payroll_month.isoformat(),
    }

    leave_filters = {
        "leave_year": leave_year,
    }

    attendance_period = {
        "start_date": attendance_date.isoformat(),
        "end_date": attendance_date.isoformat(),
    }

    employee_server = create_hr_mcp_server(
        principal=employee
    )

    hr_server = create_hr_mcp_server(
        principal=hr_manager
    )

    completed = 0

    async with asyncio.timeout(120):

        async with Client(employee_server) as client:

            # TEST 1: Tool discovery

            tools = await client.list_tools()

            registered_names = {
                tool.name
                for tool in tools.tools
            }

            assert len(registered_names) == 19

            print(
                f"\nRegistered MCP tools: "
                f"{len(registered_names)}"
            )

            completed += 1

            employee_cases = [
                (
                    "Employee personal payroll",
                    "get_my_payroll",
                    {"filters": payroll_filters},
                    True,
                ),
                (
                    "Employee personal salary",
                    "get_my_salary",
                    {"filters": {}},
                    True,
                ),
                (
                    "Unauthorized employee payroll",
                    "get_employee_payroll",
                    {
                        "request": {
                            "employee_id": other_employee_id,
                            **payroll_filters,
                        }
                    },
                    False,
                ),
                (
                    "Unauthorized employee salary",
                    "get_employee_salary",
                    {
                        "request": {
                            "employee_id": other_employee_id
                        }
                    },
                    False,
                ),
                (
                    "Unauthorized organization payroll",
                    "get_organization_payroll",
                    {"filters": payroll_filters},
                    False,
                ),
                (
                    "Employee personal leave balances",
                    "get_my_leave_balances",
                    {"filters": leave_filters},
                    True,
                ),
                (
                    "Employee personal leave requests",
                    "get_my_leave_requests",
                    {"filters": leave_filters},
                    True,
                ),
                (
                    "Unauthorized employee leave balance",
                    "get_employee_leave_balances",
                    {
                        "request": {
                            "employee_id": other_employee_id,
                            **leave_filters,
                        }
                    },
                    False,
                ),
                (
                    "Unauthorized employee leave requests",
                    "get_employee_leave_requests",
                    {
                        "request": {
                            "employee_id": other_employee_id,
                            **leave_filters,
                        }
                    },
                    False,
                ),
                (
                    "Unauthorized organization leave",
                    "get_organization_leave",
                    {"filters": leave_filters},
                    False,
                ),
                (
                    "Unauthorized department attendance",
                    "get_department_attendance",
                    {"period": attendance_period},
                    False,
                ),
            ]

            for title, tool, args, allowed in (
                employee_cases
            ):

                result = await verify_tool(
                    client,
                    title,
                    tool,
                    args,
                    allowed,
                )

                if allowed:

                    assert (
                        result["data"]["employee_id"]
                        == employee.employee_id
                    )

                completed += 1

        async with Client(hr_server) as client:

            hr_cases = [
                (
                    "HR organization payroll",
                    "get_organization_payroll",
                    {"filters": payroll_filters},
                    True,
                ),
                (
                    "HR departmental payroll",
                    "get_department_payroll",
                    {"filters": payroll_filters},
                    True,
                ),
                (
                    "HR organization leave summary",
                    "get_organization_leave",
                    {"filters": leave_filters},
                    True,
                ),
                (
                    "HR employee leave balance",
                    "get_employee_leave_balances",
                    {
                        "request": {
                            "employee_id": other_employee_id,
                            **leave_filters,
                        }
                    },
                    True,
                ),
                (
                    "HR employee payroll",
                    "get_employee_payroll",
                    {
                        "request": {
                            "employee_id": other_employee_id,
                            **payroll_filters,
                        }
                    },
                    True,
                ),
                (
                    "HR departmental attendance",
                    "get_department_attendance",
                    {"period": attendance_period},
                    True,
                ),
            ]

            for title, tool, args, allowed in hr_cases:

                await verify_tool(
                    client,
                    title,
                    tool,
                    args,
                    allowed,
                )

                completed += 1

    print("\n" + "=" * 70)
    print("MCP PAYROLL AND LEAVE TEST SUMMARY")
    print("=" * 70)

    print(f"Scenarios completed: {completed}")

    print("Registered MCP tools: 19")

    print("Gemini API calls: 0")

    print(
        "\nAll MCP Payroll and Leave checks passed."
    )


if __name__ == "__main__":

    asyncio.run(main())