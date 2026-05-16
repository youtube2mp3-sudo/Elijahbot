from datetime import datetime, timezone
from database import database as db


async def check_cooldown(user_id: int, command: str) -> int | None:
    row = await db.fetchrow(
        "SELECT expires_at FROM cooldowns WHERE user_id = $1 AND command = $2",
        user_id, command,
    )
    if not row:
        return None
    now = datetime.now(timezone.utc)
    expires = row["expires_at"]
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    remaining = int((expires - now).total_seconds())
    return remaining if remaining > 0 else None


async def set_cooldown(user_id: int, command: str, seconds: int) -> None:
    from datetime import timedelta
    expires = datetime.now(timezone.utc) + timedelta(seconds=seconds)
    await db.execute(
        """
        INSERT INTO cooldowns (user_id, command, expires_at)
        VALUES ($1, $2, $3)
        ON CONFLICT (user_id, command) DO UPDATE SET expires_at = $3
        """,
        user_id, command, expires,
    )


async def clear_cooldown(user_id: int, command: str) -> None:
    await db.execute(
        "DELETE FROM cooldowns WHERE user_id = $1 AND command = $2",
        user_id, command,
    )


def format_seconds(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        m, s = divmod(seconds, 60)
        return f"{m}m {s}s"
    h, r = divmod(seconds, 3600)
    m, s = divmod(r, 60)
    return f"{h}h {m}m {s}s"
