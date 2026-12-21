from logging.config import fileConfig

from alembic import context

from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from pgvector.sqlalchemy import VECTOR

from backend.app.db.base import Base
from backend.migration_config import get_migration_url

# Register all SQLAlchemy models
import backend.app.models


config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


target_metadata = Base.metadata


def render_item(type_, obj, autogen_context):

    if type_ == "type" and isinstance(obj, VECTOR):

        autogen_context.imports.add(
            "from pgvector.sqlalchemy import VECTOR"
        )

        return f"VECTOR({obj.dim!r})"

    return False


def run_migrations_offline():

    context.configure(
        url=get_migration_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        render_item=render_item
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():

    connectable = create_engine(
        get_migration_url(),
        poolclass=NullPool
    )

    with connectable.connect() as connection:

        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            render_item=render_item
        )

        with context.begin_transaction():
            context.run_migrations()

    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()