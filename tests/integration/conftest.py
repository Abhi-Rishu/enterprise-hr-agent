import pytest

from sqlalchemy import create_engine, delete
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool

from backend.app.db.session import (
    SessionLocal,
    engine,
)
from backend.app.models.auth_session import (
    auth_sessions,
)
from backend.app.services.session_service import (
    SessionService,
)
from backend.migration_config import (
    get_migration_url,
)


@pytest.fixture
def committed_session_factory():

    runtime_url = engine.url
    owner_url = make_url(get_migration_url())

    for url in [runtime_url, owner_url]:

        assert url.host in {
            "localhost",
            "127.0.0.1",
        }

        assert url.database == "workforceiq"
        assert url.port == 5433

    created_session_ids = []

    def create(principal):

        with SessionLocal() as db:

            credentials = (
                SessionService.create_session(
                    db,
                    principal,
                )
            )

            created_session_ids.append(
                credentials.session_id
            )

            db.commit()

            return credentials

    try:

        yield create

    finally:

        if created_session_ids:

            owner_engine = create_engine(
                owner_url,
                poolclass=NullPool,
            )

            try:

                with owner_engine.begin() as connection:

                    connection.execute(
                        delete(auth_sessions).where(
                            auth_sessions.c.id.in_(
                                created_session_ids
                            )
                        )
                    )

            finally:
                owner_engine.dispose()