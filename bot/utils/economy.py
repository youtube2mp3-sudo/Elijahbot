import random
import logging
from datetime import datetime, timezone
from database import database as db

log = logging.getLogger("elijah.economy")


async def ensure_user(user_id: int, username: str) -> None:
    await db.execute(
        """
        INSERT INTO users (user_id, username)
        VALUES ($1, $2)
        ON CONFLICT (user_id) DO UPDATE SET username = $2, updated_at = NOW()
        """,
        user_id, username,
    )
    await db.execute(
        """
        INSERT INTO user_preferences (user_id) VALUES ($1)
        ON CONFLICT (user_id) DO NOTHING
        """,
        user_id,
    )


async def get_user(user_id: int):
    return await db.fetchrow("SELECT * FROM users WHERE user_id = $1", user_id)


async def add_coins(user_id: int, amount: int) -> int:
    row = await db.fetchrow(
        "UPDATE users SET balance = balance + $1, updated_at = NOW() WHERE user_id = $2 RETURNING balance",
        amount, user_id,
    )
    return row["balance"] if row else 0


async def remove_coins(user_id: int, amount: int) -> bool:
    row = await db.fetchrow("SELECT balance FROM users WHERE user_id = $1", user_id)
    if not row or row["balance"] < amount:
        return False
    await db.execute(
        "UPDATE users SET balance = balance - $1, updated_at = NOW() WHERE user_id = $2",
        amount, user_id,
    )
    return True


async def add_xp(user_id: int, amount: int, xp_boost: float = 1.0) -> tuple[int, int, bool]:
    actual = int(amount * xp_boost)
    row = await db.fetchrow(
        "UPDATE users SET xp = xp + $1, updated_at = NOW() WHERE user_id = $2 RETURNING xp",
        actual, user_id,
    )
    if not row:
        return 0, 1, False
    return row["xp"], 1, False


async def check_achievement(user_id: int, trigger_key: str) -> dict | None:
    ach = await db.fetchrow(
        "SELECT * FROM achievements WHERE trigger_key = $1", trigger_key
    )
    if not ach:
        return None
    existing = await db.fetchrow(
        "SELECT 1 FROM user_achievements WHERE user_id = $1 AND achievement_id = $2",
        user_id, ach["achievement_id"],
    )
    if existing:
        return None
    await db.execute(
        "INSERT INTO user_achievements (user_id, achievement_id) VALUES ($1, $2) ON CONFLICT DO NOTHING",
        user_id, ach["achievement_id"],
    )
    if ach["reward_coins"]:
        await add_coins(user_id, ach["reward_coins"])
    return dict(ach)


async def handle_message_reward(user_id: int, username: str) -> tuple[int, bool]:
    from config import COINS_PER_MESSAGE, MESSAGE_REWARD_COOLDOWN
    await ensure_user(user_id, username)
    row = await db.fetchrow(
        "SELECT last_message_reward, total_messages FROM users WHERE user_id = $1", user_id
    )
    now = datetime.now(timezone.utc)
    last = row["last_message_reward"]
    new_msgs = row["total_messages"] + 1

    await db.execute(
        "UPDATE users SET total_messages = $1, updated_at = NOW() WHERE user_id = $2",
        new_msgs, user_id,
    )

    if new_msgs == 1:
        await check_achievement(user_id, "first_message")
    if new_msgs == 100:
        await check_achievement(user_id, "messages_100")
    if new_msgs == 1000:
        await check_achievement(user_id, "messages_1000")

    if last:
        if last.tzinfo is None:
            last = last.replace(tzinfo=timezone.utc)
        if (now - last).total_seconds() < MESSAGE_REWARD_COOLDOWN:
            return 0, False

    coins = random.randint(*COINS_PER_MESSAGE)
    await db.execute(
        "UPDATE users SET last_message_reward = $1, updated_at = NOW() WHERE user_id = $2",
        now, user_id,
    )
    await add_coins(user_id, coins)
    return coins, False
