import math

from backend.app.services.embedding_service import (
    embedding_service,
)


def cosine_similarity(
    first: list[float],
    second: list[float],
) -> float:

    if len(first) != len(second):

        raise ValueError(
            "Vector dimensions must match."
        )

    dot_product = sum(
        a * b
        for a, b in zip(first, second)
    )

    first_norm = math.hypot(*first)
    second_norm = math.hypot(*second)

    if first_norm == 0 or second_norm == 0:

        raise ValueError(
            "Cannot compare zero vectors."
        )

    return dot_product / (
        first_norm * second_norm
    )


def main():

    print("=" * 60)
    print("WorkforceIQ AI - Gemini Embedding Test")
    print("=" * 60)

    print(
        f"Model: {embedding_service.model_name}"
    )

    print(
        f"Model key: {embedding_service.model_key}"
    )

    documents = [

        (
            "Work From Home Policy",
            (
                "Eligible employees may request up to "
                "two work-from-home days per week "
                "with manager approval."
            ),
        ),

        (
            "Travel Reimbursement Policy",
            (
                "Employees should submit expense "
                "receipts within seven calendar days "
                "after completing business travel."
            ),
        ),
    ]

    print("\nTEST 1: Document embeddings")

    vectors = embedding_service.embed_documents(
        documents
    )

    assert len(vectors) == 2

    for index, vector in enumerate(vectors):

        assert len(vector) == 768

        assert math.isclose(
            math.hypot(*vector),
            1.0,
            rel_tol=1e-6,
        )

        print(
            f"Document {index + 1}: "
            f"{len(vector)} dimensions"
        )

    print("TEST PASSED")

    print("\nTEST 2: Query embedding")

    query = (
        "How many days per week "
        "can I work remotely?"
    )

    query_vector = (
        embedding_service.embed_query(query)
    )

    assert len(query_vector) == 768

    print(
        f"Query dimensions: {len(query_vector)}"
    )

    print("TEST PASSED")

    print("\nTEST 3: Semantic similarity")

    wfh_similarity = cosine_similarity(
        query_vector,
        vectors[0],
    )

    travel_similarity = cosine_similarity(
        query_vector,
        vectors[1],
    )

    print(f"Query: {query}")

    print(
        "Work From Home similarity: "
        f"{wfh_similarity:.6f}"
    )

    print(
        "Travel Reimbursement similarity: "
        f"{travel_similarity:.6f}"
    )

    assert wfh_similarity > travel_similarity, (
        "The relevant document should rank "
        "above the unrelated document."
    )

    print("TEST PASSED")

    print("\n" + "=" * 60)
    print("EMBEDDING TEST SUMMARY")
    print("=" * 60)

    print("Document embeddings: 2")
    print("Query embeddings: 1")
    print("Vector dimensions: 768")
    print("Scenarios passed: 3")

    print(
        "\nAll live embedding checks passed."
    )


if __name__ == "__main__":

    main()