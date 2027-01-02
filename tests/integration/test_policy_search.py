from datetime import (
    date,
    datetime,
    timedelta,
    timezone,
)

from uuid import uuid4

import pytest

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from backend.migration_config import (
    get_migration_url,
)

from backend.app.models.document import (
    HRDocument,
    DocumentEmbedding,
)

from backend.app.models.role import Permission

from backend.app.repositories.policy_repository import (
    PolicyRepository,
)

from scripts.ingest_hr_policies import (
    guard_local_database,
)


GENERAL = "policy:read:general"

RESTRICTED = "policy:read:restricted"

QUERY_VECTOR = [1.0] + [0.0] * 767


@pytest.fixture
def catalog():

    url = get_migration_url()

    guard_local_database(url)

    engine = create_engine(
        url,
        poolclass=NullPool,
    )

    unique = uuid4().hex

    prefix = (
        f"TEST-{unique[:10].upper()}"
    )

    model_key = f"test-retrieval-{unique}"

    try:

        with Session(engine) as db:

            def add_document(
                code,
                permission=GENERAL,
                version=1,
                status="published",
                effective_date=None,
                vector=None,
                model=None,
            ):

                permission_id = db.scalar(
                    select(Permission.id)
                    .where(
                        Permission.code
                        == permission
                    )
                )

                assert permission_id is not None

                policy_code = (
                    f"{prefix}-{code}"
                )

                document = HRDocument(
                    policy_code=policy_code,

                    title=f"Test Policy {code}",

                    version_number=version,

                    source_name=(
                        policy_code.lower() + ".md"
                    ),

                    content_sha256="a" * 64,

                    effective_date=(
                        effective_date
                        or date.today()
                    ),

                    required_permission_id=(
                        permission_id
                    ),

                    status=status,

                    published_at=(
                        datetime.now(timezone.utc)

                        if status != "draft"

                        else None
                    ),
                )

                db.add(document)

                db.flush()

                db.add(
                    DocumentEmbedding(
                        document_id=document.id,

                        chunk_index=0,

                        content=(
                            f"Test content {code} "
                            f"version {version}."
                        ),

                        section_title="Test Section",

                        embedding_model=(
                            model or model_key
                        ),

                        embedding=(
                            vector

                            if vector is not None

                            else QUERY_VECTOR
                        ),
                    )
                )

                db.flush()

                return policy_code

            def search(
                permissions,
                top_k=10,
                threshold=0.40,
            ):

                return PolicyRepository.search(
                    db=db,

                    query_vector=QUERY_VECTOR,

                    embedding_model=model_key,

                    allowed_permissions=frozenset(
                        permissions
                    ),

                    top_k=top_k,

                    min_similarity=threshold,
                )

            try:

                yield add_document, search

            finally:

                db.rollback()

    finally:

        engine.dispose()


def test_restricted_document_filtering(
    catalog,
):

    add_document, search = catalog

    general_code = add_document(
        "GENERAL",
        permission=GENERAL,
    )

    restricted_code = add_document(
        "RESTRICTED",
        permission=RESTRICTED,
    )

    employee_results = search(
        {GENERAL}
    )

    assert {
        item.policy_code
        for item in employee_results
    } == {general_code}

    hr_results = search(
        {GENERAL, RESTRICTED}
    )

    assert {
        item.policy_code
        for item in hr_results
    } == {
        general_code,
        restricted_code,
    }


def test_latest_version_cannot_bypass_permissions(
    catalog,
):

    add_document, search = catalog

    code = add_document(
        "VERSIONED",

        permission=GENERAL,

        version=1,
    )

    add_document(
        "VERSIONED",

        permission=RESTRICTED,

        version=2,
    )

    employee_results = search(
        {GENERAL}
    )

    assert employee_results == []

    hr_results = search(
        {GENERAL, RESTRICTED}
    )

    assert len(hr_results) == 1

    assert hr_results[0].policy_code == code

    assert hr_results[0].version_number == 2


def test_inactive_policies_are_excluded(
    catalog,
):

    add_document, search = catalog

    active_code = add_document(
        "ACTIVE"
    )

    add_document(
        "DRAFT",
        status="draft",
    )

    add_document(
        "RETIRED",
        status="retired",
    )

    add_document(
        "FUTURE",

        effective_date=(
            date.today()
            + timedelta(days=30)
        ),
    )

    results = search(
        {GENERAL}
    )

    assert [
        item.policy_code
        for item in results
    ] == [active_code]


def test_embedding_model_isolation(
    catalog,
):

    add_document, search = catalog

    matching_code = add_document(
        "MATCHING"
    )

    add_document(
        "OLDMODEL",

        model="different-embedding-model",
    )

    results = search(
        {GENERAL}
    )

    assert [
        item.policy_code
        for item in results
    ] == [matching_code]


def test_similarity_ranking_and_limit(
    catalog,
):

    add_document, search = catalog

    relevant_code = add_document(
        "RELEVANT"
    )

    related_code = add_document(
        "RELATED",

        vector=(
            [0.8, 0.6]
            + [0.0] * 766
        ),
    )

    add_document(
        "UNRELATED",

        vector=(
            [0.0, 1.0]
            + [0.0] * 766
        ),
    )

    results = search(
        {GENERAL}
    )

    assert [
        item.policy_code
        for item in results
    ] == [
        relevant_code,
        related_code,
    ]

    assert (
        results[0].similarity_score
        > results[1].similarity_score
    )

    limited = search(
        {GENERAL},
        top_k=1,
    )

    assert len(limited) == 1

    assert (
        limited[0].policy_code
        == relevant_code
    )