from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import configure_mappers
from sqlalchemy.schema import CreateTable

from backend.app.db.base import Base
from backend.app.models import Employee, User


CORE_TABLES = {
    "roles",
    "permissions",
    "role_permissions",
    "departments",
    "employees",
    "users"
}


def test_core_models_registered():

    assert CORE_TABLES.issubset(Base.metadata.tables)


def test_employee_relationships():

    configure_mappers()

    mapper = inspect(Employee)

    assert mapper.relationships["manager"].uselist is False
    assert mapper.relationships["direct_reports"].uselist is True
    assert mapper.relationships["user"].uselist is False


def test_user_constraints():

    assert User.__table__.c.role_id.nullable is False

    assert User.__table__.c.employee_id.unique is True

    assert User.__table__.c.employee_id.nullable is True


def test_role_permission_primary_key():

    table = Base.metadata.tables["role_permissions"]

    assert set(table.primary_key.columns.keys()) == {
        "role_id",
        "permission_id"
    }


def test_postgresql_ddl_compilation():

    for table_name in CORE_TABLES:

        table = Base.metadata.tables[table_name]

        ddl = str(
            CreateTable(table).compile(
                dialect=postgresql.dialect()
            )
        )

        assert "CREATE TABLE" in ddl