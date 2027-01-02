from backend.app.db.session import SessionLocal

from backend.app.schemas.policy import (
    PolicySearchQuery,
)

from backend.app.services.policy_retrieval_service import (
    policy_retrieval_service,
)

from scripts.test_employee_agent import (
    load_demo_principal,
)


RESTRICTED_POLICY_CODE = "HR-PERFORMANCE"


def print_heading(title):

    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def search_policies(
    db,
    principal,
    query,
):

    print(f"\nRole: {principal.role}")
    print(f"Query: {query}")

    result = policy_retrieval_service.search(
        db=db,
        principal=principal,
        filters=PolicySearchQuery(
            query=query,
            top_k=5,
        ),
    )

    print(f"\nMatches found: {result.match_count}")

    for index, match in enumerate(
        result.matches,
        start=1,
    ):

        print(f"\nResult {index}")

        print(
            f"  Policy Code: {match.policy_code}"
        )

        print(
            f"  Title: {match.title}"
        )

        print(
            f"  Version: {match.version_number}"
        )

        print(
            f"  Source: {match.source_name}"
        )

        print(
            f"  Section: {match.section_title}"
        )

        print(
            f"  Similarity: "
            f"{match.similarity_score:.4f}"
        )

    return result


def main():

    print_heading(
        "WorkforceIQ AI - Live Policy Retrieval Test"
    )

    with SessionLocal() as db:

        employee = load_demo_principal(
            db,
            "employee",
        )

        hr_manager = load_demo_principal(
            db,
            "hr_manager",
        )

        # =============================================
        # TEST 1: General policy retrieval
        # =============================================

        print_heading(
            "TEST 1: Employee General Policy Retrieval"
        )

        employee_result = search_policies(
            db=db,

            principal=employee,

            query=(
                "What is the company's "
                "work-from-home policy and "
                "remote working limit?"
            ),
        )

        assert employee_result.match_count > 0, (
            "Expected matching general policies."
        )

        assert any(
            "remote working limit"
            in (match.section_title or "").lower()

            for match in employee_result.matches
        ), "Expected relevant remote working policy."

        assert all(
            match.policy_code
            != RESTRICTED_POLICY_CODE

            for match in employee_result.matches
        )

        print("\nTEST PASSED")

        # =============================================
        # TEST 2: Authorized restricted policy
        # =============================================

        print_heading(
            "TEST 2: HR Manager Restricted Policy Access"
        )

        restricted_query = (
            "What are the internal HR performance "
            "calibration procedures and guidelines?"
        )

        hr_result = search_policies(
            db=db,

            principal=hr_manager,

            query=restricted_query,
        )

        assert hr_result.match_count > 0, (
            "Expected matching HR policies."
        )

        assert any(
            match.policy_code
            == RESTRICTED_POLICY_CODE

            for match in hr_result.matches
        ), "Expected authorized restricted policy."

        print("\nTEST PASSED")

        # =============================================
        # TEST 3: Unauthorized restricted policy
        # =============================================

        print_heading(
            "TEST 3: Employee Restricted Policy Protection"
        )

        restricted_result = search_policies(
            db=db,

            principal=employee,

            query=restricted_query,
        )

        assert all(
            match.policy_code
            != RESTRICTED_POLICY_CODE

            for match in restricted_result.matches
        ), "Restricted policy exposure detected."

        print(
            "\nBackend policy authorization verified."
        )

        print("\nTEST PASSED")

    print_heading(
        "LIVE POLICY RETRIEVAL TEST SUMMARY"
    )

    print("Scenarios completed: 3")
    print("Scenarios passed: 3")
    print("Scenarios failed: 0")

    print(
        "\nAll live policy retrieval checks passed."
    )


if __name__ == "__main__":

    main()