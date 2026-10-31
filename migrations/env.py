from alembic import context
from sqlalchemy import create_engine

from start_api.config import settings
from start_api.models import Base

config = settings()
url = (config.migration_database_url or config.database_url).get_secret_value()

if context.is_offline_mode():
    context.configure(url=url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with create_engine(url).connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
