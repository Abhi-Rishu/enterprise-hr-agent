from sqlalchemy import inspect, text

from backend.app.db.base import Base
from backend.app.db.session import engine

import backend.app.models


def test_all_tables_created():

    inspector = inspect(engine)

    database_tables = set(
        inspector.get_table_names(schema="public")
    )

    expected_tables = set(Base.metadata.tables.keys())

    assert expected_tables.issubset(database_tables)

    assert "alembic_version" in database_tables


def test_application_table_permissions():

    with engine.connect() as connection:

        result = connection.execute(
            text(
                """
                SELECT
                    has_table_privilege(
                        current_user,
                        'public.payroll',
                        'SELECT'
                    ),
                    has_table_privilege(
                        current_user,
                        'public.payroll',
                        'UPDATE'
                    ),
                    has_table_privilege(
                        current_user,
                        'public.leave_requests',
                        'INSERT'
                    ),
                    has_table_privilege(
                        current_user,
                        'public.employees',
                        'DELETE'
                    )
                """
            )
        ).one()

        assert tuple(result) == (
            True,
            False,
            True,
            False
        )


def test_leave_balance_column_permissions():

    with engine.connect() as connection:

        result = connection.execute(
            text(
                """
                SELECT
                    has_column_privilege(
                        current_user,
                        'public.leave_balances',
                        'used_days',
                        'UPDATE'
                    ),
                    has_column_privilege(
                        current_user,
                        'public.leave_balances',
                        'allocated_days',
                        'UPDATE'
                    )
                """
            )
        ).one()

        assert tuple(result) == (True, False)


def test_audit_log_insert_only_permissions():

    with engine.connect() as connection:

        result = connection.execute(
            text(
                """
                SELECT
                    has_table_privilege(
                        current_user,
                        'public.audit_logs',
                        'INSERT'
                    ),
                    has_table_privilege(
                        current_user,
                        'public.audit_logs',
                        'SELECT'
                    ),
                    has_table_privilege(
                        current_user,
                        'public.audit_logs',
                        'UPDATE'
                    ),
                    has_table_privilege(
                        current_user,
                        'public.audit_logs',
                        'DELETE'
                    )
                """
            )
        ).one()

        assert tuple(result) == (
            True,
            False,
            False,
            False
        )