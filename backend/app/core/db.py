from sqlmodel import Session, create_engine

from app.core.config import settings

engine = create_engine(str(settings.DATABASE_URL), pool_pre_ping=True)


# Make sure all SQLModel models are imported (app.models) before initializing
# the DB, otherwise SQLModel might fail to initialize relationships properly.
# See: https://github.com/fastapi/full-stack-fastapi-template/issues/28


def init_db(session: Session) -> None:
    # Tables are created with Alembic migrations (see app/alembic). There is no
    # seed data: this is a single-user, no-auth local tool with no superuser.
    pass
