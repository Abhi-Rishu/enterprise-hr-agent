import argparse

from backend.app.agents.context import AgentContext

from backend.app.agents.tool_provider import (
    ToolBackend,
)

from backend.app.db.session import SessionLocal

from backend.app.graph.supervisor import (
    SupervisorAgent,
)

from backend.app.schemas.ai import AgentType

from backend.app.schemas.supervisor import (
    SupervisorStatus,
)

from scripts.test_employee_agent import (
    load_demo_principal,
)
from backend.app.core.config import settings

RESTRICTED_POLICY_CODE = "HR-PERFORMANCE"


def print_heading(title):

    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def run_case(
    db,
    role,
    title,
    query,
    required_text=None,
    forbidden_text=None,
    require_citations=False,
):

    print_heading(title)

    principal = load_demo_principal(
        db,
        role,
    )

    supervisor = SupervisorAgent(
        context=AgentContext(
            db=db,
            principal=principal,
        ),

        tool_backend=ToolBackend(
            settings.hr_tool_backend
        ),
    )

    print(f"Role: {principal.role}")

    print(f"Query: {query}")

    response = supervisor.run(
        query
    )

    selected_agent = (
        response.selected_agent.value

        if response.selected_agent is not None

        else None
    )

    print(
        f"\nSelected Agent: {selected_agent}"
    )

    print(
        f"Status: {response.status.value}"
    )

    assert (
        response.selected_agent
        == AgentType.HR_POLICY
    ), "Unexpected Supervisor routing."

    assert (
        response.status
        == SupervisorStatus.SUCCESS
    ), "HR Policy Agent execution failed."

    assert response.agent_response is not None

    worker = response.agent_response

    assert len(worker.tools_used) == 1

    execution = worker.tools_used[0]

    assert (
        execution.tool_name
        == "search_hr_policies"
    )

    assert execution.success is True

    if required_text is not None:

        assert (
            required_text.lower()
            in response.answer.lower()
        ), (
            "Expected policy evidence "
            "was not found."
        )

    if forbidden_text is not None:

        assert (
            forbidden_text.lower()
            not in response.answer.lower()
        ), "Restricted policy exposure detected."

    if require_citations:

        assert (
            "[Source "
            in response.answer
        ), "Expected verified source citation."

        assert (
            "**Sources:**"
            in response.answer
        ), "Expected source details."

    print("\nAgent Response:")

    print(response.answer)

    print("\nTools Used:")

    print(
        f"  - {execution.tool_name}"
        f" | Success: {execution.success}"
    )

    print(
        f"\nGeneration iterations: "
        f"{worker.iterations}"
    )

    print("\nTEST PASSED")

    return response


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--case",

        choices=[
            "all",
            "general",
            "restricted-hr",
            "restricted-employee",
        ],

        default="all",
    )

    args = parser.parse_args()

    print_heading(
        "WorkforceIQ AI - Live HR Policy Supervisor Test"
    )

    print(
    f"Tool Backend: {settings.hr_tool_backend}"
    )

    restricted_query = (
        "What are the internal HR performance "
        "calibration procedures and guidelines?"
    )

    completed = 0

    with SessionLocal() as db:

        # =========================================
        # TEST 1: General policy question
        # =========================================

        if args.case in ("all", "general"):

            run_case(
                db=db,

                role="employee",

                title=(
                    "TEST 1: Employee General Policy"
                ),

                query=(
                    "What is the company's "
                    "work-from-home policy and "
                    "remote working limit?"
                ),

                required_text=(
                    "Remote Working Limit"
                ),

                forbidden_text=(
                    RESTRICTED_POLICY_CODE
                ),

                require_citations=True,
            )

            completed += 1

        # =========================================
        # TEST 2: Authorized restricted policy
        # =========================================

        if args.case in (
            "all",
            "restricted-hr",
        ):

            run_case(
                db=db,

                role="hr_manager",

                title=(
                    "TEST 2: HR Manager Restricted Policy"
                ),

                query=restricted_query,

                required_text=(
                    RESTRICTED_POLICY_CODE
                ),

                require_citations=True,
            )

            completed += 1

        # =========================================
        # TEST 3: Restricted policy protection
        # =========================================

        if args.case in (
            "all",
            "restricted-employee",
        ):

            run_case(
                db=db,

                role="employee",

                title=(
                    "TEST 3: Employee Restricted "
                    "Policy Protection"
                ),

                query=restricted_query,

                forbidden_text=(
                    RESTRICTED_POLICY_CODE
                ),
            )

            print(
                "Restricted policy citation "
                "was not exposed."
            )

            completed += 1

    print_heading(
        "LIVE HR POLICY SUPERVISOR TEST SUMMARY"
    )

    print(
        f"Scenarios completed: {completed}"
    )

    print(
        f"Scenarios passed: {completed}"
    )

    print("Scenarios failed: 0")

    print(
        "\nAll selected live HR policy "
        "Supervisor checks passed."
    )


if __name__ == "__main__":

    main()