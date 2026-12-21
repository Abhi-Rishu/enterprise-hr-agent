import pytest

from sqlalchemy import text

from backend.app.db.session import engine


def test_database_connection():

    with engine.connect() as connection:

        result = connection.execute(
            text("SELECT 1")
        ).scalar_one()

        assert result == 1


def test_database_identity():

    with engine.connect() as connection:

        result = connection.execute(
            text("SELECT current_database(), current_user")
        ).one()

        assert result[0] == "workforceiq"
        assert result[1] == "workforceiq_app"


def test_restricted_database_role():

    with engine.connect() as connection:

        result = connection.execute(
            text(
                """
                SELECT rolsuper, rolbypassrls
                FROM pg_roles
                WHERE rolname = current_user
                """
            )
        ).one()

        assert result[0] is False
        assert result[1] is False

        can_create = connection.execute(
            text(
                """
                SELECT has_schema_privilege(
                    current_user,
                    'public',
                    'CREATE'
                )
                """
            )
        ).scalar_one()

        assert can_create is False


def test_pgvector_extension():

    with engine.connect() as connection:

        result = connection.execute(
            text(
                """
                SELECT extname
                FROM pg_extension
                WHERE extname = 'vector'
                """
            )
        ).scalar_one()

        assert result == "vector"


def test_vector_distance():

    with engine.connect() as connection:

        result = connection.execute(
            text(
                """
                SELECT
                    CAST('[1,2,3]' AS vector)
                    <->
                    CAST('[1,2,4]' AS vector)
                """
            )
        ).scalar_one()

        assert result == pytest.approx(1.0)