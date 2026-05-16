import asyncpg
import asyncio
import logging
from config import DATABASE_URL

log = logging.getLogger("elijah.db")

_pool: asyncpg.Pool | None = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None or _pool._closed:
        _pool = await create_pool()
    return _pool


async def create_pool() -> asyncpg.Pool:
    retries = 5
    for attempt in range(1, retries + 1):
        try:
            pool = await asyncpg.create_pool(
                dsn=DATABASE_URL,
                min_size=2,
                max_size=10,
                command_timeout=30,
                server_settings={"application_name": "elijah-bot"},
            )
            log.info("Database pool created successfully.")
            return pool
        except Exception as e:
            log.error("DB connection attempt %d/%d failed: %s", attempt, retries, e)
            if attempt < retries:
                await asyncio.sleep(2 ** attempt)
    raise RuntimeError("Could not connect to the database after multiple retries.")


async def close_pool() -> None:
    global _pool
    if _pool and not _pool._closed:
        await _pool.close()
        log.info("Database pool closed.")


async def fetch(query: str, *args):
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetch(query, *args)


async def fetchrow(query: str, *args):
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetchrow(query, *args)


async def fetchval(query: str, *args):
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetchval(query, *args)


async def execute(query: str, *args):
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.execute(query, *args)


async def executemany(query: str, args_list):
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.executemany(query, args_list)
