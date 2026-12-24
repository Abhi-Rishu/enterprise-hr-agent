
from backend.app.schemas.ai import IntentClassification
from backend.app.services.llm_service import llm_service


def main():

    print("=" * 60)
    print("WorkforceIQ AI - LLM Service Test")
    print("=" * 60)

    print("\nTEST 1: Normal text generation\n")

    response = llm_service.generate(
        system_prompt=(
            "You are WorkforceIQ AI, "
            "an enterprise HR assistant."
        ),
        user_prompt=(
            "Introduce yourself in two short sentences."
        )
    )

    print(response.content)

    print("\nToken Usage:")
    print(response.usage.model_dump())

    print("\n" + "=" * 60)

    print("\nTEST 2: Structured intent classification\n")

    result = llm_service.generate_structured(
        system_prompt=(
            "You are an enterprise HR intent classifier. "
            "Classify the user's request into the most "
            "appropriate agent category. "
            "Do not answer the actual HR question. "
            "If the request is ambiguous, indicate that "
            "clarification is required."
        ),
        user_prompt=(
            "How many employees are absent today?"
        ),
        schema=IntentClassification
    )

    print(result.model_dump_json(indent=4))

    print("\nAll LLM integration tests passed.")


if __name__ == "__main__":
    main()
