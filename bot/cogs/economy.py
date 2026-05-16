import logging
from datetime import datetime, timezone

import discord
from discord.ext import commands

import config
from utils.embeds import send_response
from utils.economy import ensure_user, get_user, add_coins
from utils.checks import is_owner
from database import database as db

log = logging.getLogger("elijah.cogs.economy")


class Economy(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="balance", aliases=["bal", "coins", "wallet"])
    async def balance_cmd(self, ctx, member: discord.Member = None):
        """check your coin balance or someone else's"""
        target = member or ctx.author
        await ensure_user(target.id, str(target))
        row = await get_user(target.id)
        bal = row["balance"] if row else 0
        await send_response(
            ctx,
            title=f"{target.display_name}'s wallet",
            description=f"**{bal:,}** coins",
            plain_text=f"{target.display_name} has {bal:,} coins",
        )

    @commands.command(name="daily")
    async def daily_cmd(self, ctx):
        """claim your daily coins, streak bonuses apply"""
        await ensure_user(ctx.author.id, str(ctx.author))
        row = await get_user(ctx.author.id)
        now = datetime.now(timezone.utc)
        last = row["last_daily"]
        streak = row["daily_streak"]

        if last:
            if last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
            diff = (now - last).total_seconds()
            if diff < 86400:
                remaining = int(86400 - diff)
                h, r = divmod(remaining, 3600)
                m, s = divmod(r, 60)
                await ctx.send(f"already claimed today, come back in **{h}h {m}m {s}s**")
                return
            if diff > 172800:
                streak = 0

        streak += 1
        bonus = (streak - 1) * config.DAILY_STREAK_BONUS
        total = config.DAILY_BASE + bonus

        await db.execute(
            "UPDATE users SET last_daily = $1, daily_streak = $2, updated_at = NOW() WHERE user_id = $3",
            now, streak, ctx.author.id,
        )
        await add_coins(ctx.author.id, total)

        from utils.economy import check_achievement
        if streak >= 7:
            await check_achievement(ctx.author.id, "streak_7")

        streak_text = f"streak: **{streak}** day(s)" + (f" (+{bonus:,} bonus)" if bonus else "")
        await send_response(
            ctx,
            title="daily claimed",
            description=f"got **{total:,}** coins\n{streak_text}",
            plain_text=f"daily: +{total:,} coins, streak {streak}",
        )

    @commands.command(name="hourly")
    async def hourly_cmd(self, ctx):
        """claim your hourly coins"""
        await ensure_user(ctx.author.id, str(ctx.author))
        row = await get_user(ctx.author.id)
        now = datetime.now(timezone.utc)
        last = row["last_hourly"]

        if last:
            if last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
            diff = (now - last).total_seconds()
            if diff < 3600:
                remaining = int(3600 - diff)
                m, s = divmod(remaining, 60)
                await ctx.send(f"not yet, come back in **{m}m {s}s**")
                return

        await db.execute(
            "UPDATE users SET last_hourly = $1, updated_at = NOW() WHERE user_id = $2",
            now, ctx.author.id,
        )
        await add_coins(ctx.author.id, config.HOURLY_REWARD)

        await send_response(
            ctx,
            title="hourly reward",
            description=f"+**{config.HOURLY_REWARD:,}** coins, back in an hour",
            plain_text=f"hourly: +{config.HOURLY_REWARD:,} coins",
        )

    @commands.command(name="givecoins", hidden=True)
    @is_owner()
    async def give_coins_cmd(self, ctx, member: discord.Member, amount: int):
        """[ADMIN] give coins to a user"""
        await ensure_user(member.id, str(member))
        new_bal = await add_coins(member.id, amount)
        await ctx.send(f"gave **{amount:,}** coins to {member.mention}, they now have **{new_bal:,}**")

    @commands.command(name="takecoins", hidden=True)
    @is_owner()
    async def take_coins_cmd(self, ctx, member: discord.Member, amount: int):
        """[ADMIN] remove coins from a user"""
        await ensure_user(member.id, str(member))
        await add_coins(member.id, -amount)
        await ctx.send(f"removed **{amount:,}** coins from {member.mention}")


async def setup(bot):
    await bot.add_cog(Economy(bot))
