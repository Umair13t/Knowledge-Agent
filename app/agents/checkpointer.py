from sqlalchemy.engine import make_url
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.core.config import settings


class AgentCheckpointer:
    def __init__(self):
        self.pool = None
        self.checkpointer = None

    async def start(self):
        database_url = make_url(settings.DATABASE_URL)

        # Convert SQLAlchemy URL into a native Psycopg URL.
        conninfo = database_url.set(drivername="postgresql").render_as_string(
            hide_password=False
        )

        self.pool = AsyncConnectionPool(
            conninfo=conninfo,
            min_size=1,
            max_size=10,
            open=False,
            kwargs={
                "autocommit": True,
                "row_factory": dict_row,
                "prepare_threshold": 0,
            },
        )

        await self.pool.open()

        self.checkpointer = AsyncPostgresSaver(self.pool)

        # Create checkpoint tables and apply migrations.
        await self.checkpointer.setup()

    async def close(self):
        if self.pool:
            await self.pool.close()


agent_checkpointer = AgentCheckpointer()
