import logging
import asyncio
from datetime import datetime, timezone

import discord
from discord.ext import commands
from discord.ext import tasks

import config
from utils.economy import ensure_user, add_coins, add_xp, check_achievement
from database import database as db

log = logging.getLogger("elijah.cogs.voice_rewards")


class VoiceRewards(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.passive_income_task.start()
        self.expire_boosts_task.start()

    def cog_unload(self):
        self.passive_income_task.cancel()
        self.expire_boosts_task.cancel()

    async def handle_voice_update(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ):
        if member.bot:
            return

        await ensure_user(member.id, str(member))

        if before.channel is None and after.channel is not None:
            await db.execute(
                "INSERT INTO voice_sessions (user_id, channel_id) VALUES ($1, $2)",
                member.id, after.channel.id,
            )
            log.info("%s joined voice channel %s", member, after.channel.name)

        elif before.channel is not None and after.channel is None:
            await self._close_voice_session(member)

        elif before.channel is not None and after.channel is not None and before.channel.id != after.channel.id:
            await self._close_voice_session(member)
            await db.execute(
                "INSERT INTO voice_sessions (user_id, channel_id) VALUES ($1, $2)",
                member.id, after.channel.id,
            )

    async def _close_voice_session(self, member: discord.Member):
        session = await db.fetchrow(
            """
            SELECT * FROM voice_sessions
            WHERE user_id = $1 AND leave_time IS NULL
            ORDER BY join_time DESC
            LIMIT 1
            """,
            member.id,
        )
        if not session:
            return

        now = datetime.now(timezone.utc)
        join = session["join_time"]
        if join.tzinfo is None:
            join = join.replace(tzinfo=timezone.utc)

        minutes = max(0, int((now - join).total_seconds() / 60))
        coins_earned = minutes * config.COINS_PER_VOICE_MINUTE

        await db.execute(
            """
            UPDATE voice_sessions
            SET leave_time = $1, minutes_earned = $2, coins_earned = $3
            WHERE session_id = $4
            """,
            now, minutes, coins_earned, session["session_id"],
        )

        if minutes > 0:
            await db.execute(
                "UPDATE users SET voice_minutes = voice_minutes + $1, updated_at = NOW() WHERE user_id = $2",
                minutes, member.id,
            )
            await add_coins(member.id, coins_earned)

            total_minutes = await db.fetchval("SELECT voice_minutes FROM users WHERE user_id = $1", member.id)
            if total_minutes >= 60:
                await check_achievement(member.id, "voice_60")
            if total_minutes >= 600:
                await check_achievement(member.id, "voice_600")

            log.info("%s earned %d coins for %d voice minutes", member, coins_earned, minutes)

    @tasks.loop(hours=1)
    async def passive_income_task(self):
        log.info("Running passive income distribution.")
        rows = await db.fetch("SELECT user_id, passive_income_rate FROM users WHERE passive_income_rate > 0")
        for row in rows:
            try:
                await add_coins(row["user_id"], row["passive_income_rate"])
            except Exception as e:
                log.error("Passive income error for user %s: %s", row["user_id"], e)

    @passive_income_task.before_loop
    async def before_passive_income(self):
        await self.bot.wait_until_ready()

    @tasks.loop(minutes=30)
    async def expire_boosts_task(self):
        rows = await db.fetch(
            """
            SELECT i.user_id, s.category, s.name
            FROM inventory i
            JOIN shop_items s ON s.item_id = i.item_id
            WHERE i.is_active = TRUE
              AND i.expires_at IS NOT NULL
              AND i.expires_at < NOW()
              AND s.category IN ('boost')
            """
        )
        for row in rows:
            user_id = row["user_id"]
            name = row["name"]
            if "xp" in name.lower() or "boost" in name.lower():
                await db.execute("UPDATE users SET xp_boost = 1.0 WHERE user_id = $1", user_id)
            elif "luck" in name.lower() or "charm" in name.lower():
                await db.execute("UPDATE users SET gamble_luck_boost = 1.0 WHERE user_id = $1", user_id)
            await db.execute(
                "UPDATE inventory SET is_active = FALSE WHERE user_id = $1 AND item_id = (SELECT item_id FROM shop_items WHERE name = $2)",
                user_id, name,
            )
            log.info("Boost '%s' expired for user %s", name, user_id)

    @expire_boosts_task.before_loop
    async def before_expire_boosts(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    await bot.add_cog(VoiceRewards(bot))
