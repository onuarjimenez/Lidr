"""One async Postgres checkpointer for the process, created on first use on the project database."""

import asyncio

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

_lock = asyncio.Lock()
_pool: AsyncConnectionPool | None = None
_saver: AsyncPostgresSaver | None = None


def _dsn(database_url: str) -> str:
    return database_url.replace("postgresql+asyncpg://", "postgresql://", 1)


async def get_checkpointer(database_url: str) -> AsyncPostgresSaver:
    global _pool, _saver
    async with _lock:
        if _saver is None:
            pool = AsyncConnectionPool(
                _dsn(database_url),
                kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
                open=False,
            )
            await pool.open()
            saver = AsyncPostgresSaver(pool)
            await saver.setup()  # creates its tables if missing; safe to repeat
            _pool, _saver = pool, saver
        return _saver


async def close_checkpointer() -> None:
    global _pool, _saver
    if _pool is not None:
        await _pool.close()
    _pool = _saver = None
