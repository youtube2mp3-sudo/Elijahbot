import logging
import random
from datetime import datetime, timezone

import discord
from discord.ext import commands

import config
from utils.embeds import send_response, build_embed
from utils.economy import ensure_user, get_user, add_coins, check_achievement
from utils.cooldowns import check_cooldown, set_cooldown, format_seconds
from database import database as db

log = logging.getLogger("elijah.cogs.social")


class Social(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="profile", aliases=["p"])
    async def profile_cmd(self, ctx, member: discord.Member = None):
        """view your profile or someone else's"""
        target = member or ctx.author
        await ensure_user(target.id, str(target))
        row = await get_user(target.id)
        if not row:
            await ctx.send("no data found for that user")
            return

        marriage = await db.fetchrow(
            "SELECT user1_id, user2_id FROM marriages WHERE user1_id = $1 OR user2_id = $1",
            target.id,
        )
        if marriage:
            partner_id = marriage["user2_id"] if marriage["user1_id"] == target.id else marriage["user1_id"]
            partner = self.bot.get_user(partner_id)
            partner_name = str(partner) if partner else f"User {partner_id}"
        else:
            partner_name = "single"

        achievements_count = await db.fetchval(
            "SELECT COUNT(*) FROM user_achievements WHERE user_id = $1", target.id
        )

        title_label = row["title"] or "none"
        badge_label = row["badge"] or "none"

        embed = build_embed(
            title=f"{target.display_name}'s profile",
            thumbnail=str(target.display_avatar.url),
            fields=[
                ("title", title_label, True),
                ("badge", badge_label, True),
                ("balance", f"{row['balance']:,} coins", True),
                ("reputation", str(row["reputation"]), True),
                ("messages", f"{row['total_messages']:,}", True),
                ("voice minutes", f"{row['voice_minutes']:,}", True),
                ("achievements", str(achievements_count), True),
                ("gambling w/l", f"{row['gambling_wins']}/{row['gambling_losses']}", True),
                ("duel w/l", f"{row['duel_wins']}/{row['duel_losses']}", True),
                ("partner", partner_name, True),
            ],
        )
        await ctx.send(embed=embed)

    @commands.command(name="gift")
    async def gift_cmd(self, ctx, member: discord.Member, amount: int):
        """give coins to another user"""
        if member.id == ctx.author.id:
            await ctx.send("can't gift yourself")
            return
        if member.bot:
            await ctx.send("bots don't accept coins")
            return
        if amount <= 0:
            await ctx.send("amount has to be positive")
            return
        await ensure_user(ctx.author.id, str(ctx.author))
        await ensure_user(member.id, str(member))
        row = await get_user(ctx.author.id)
        if row["balance"] < amount:
            await ctx.send(f"you only have **{row['balance']:,}** coins, can't gift what you don't have")
            return
        await add_coins(ctx.author.id, -amount)
        await add_coins(member.id, amount)
        await send_response(
            ctx,
            title="gift sent",
            description=f"{ctx.author.mention} gifted **{amount:,}** coins to {member.mention}",
            plain_text=f"{ctx.author} gifted {amount:,} coins to {member}",
        )

    @commands.command(name="rob")
    async def rob_cmd(self, ctx, member: discord.Member):
        """try to steal coins from someone, works sometimes"""
        if member.id == ctx.author.id:
            await ctx.send("can't rob yourself lol")
            return
        if member.bot:
            await ctx.send("bots don't have coins")
            return
        await ensure_user(ctx.author.id, str(ctx.author))
        await ensure_user(member.id, str(member))

        cooldown_remaining = await check_cooldown(ctx.author.id, "rob")
        if cooldown_remaining:
            await ctx.send(f"just tried to rob someone, lay low for **{format_seconds(cooldown_remaining)}**")
            return

        victim = await get_user(member.id)
        robber = await get_user(ctx.author.id)

        if victim["balance"] < 100:
            await ctx.send(f"{member.display_name} is broke, nothing to take")
            return

        await set_cooldown(ctx.author.id, "rob", config.ROB_COOLDOWN)
        await db.execute(
            "UPDATE users SET rob_attempts = rob_attempts + 1 WHERE user_id = $1", ctx.author.id
        )

        roll = random.random()
        if roll < config.ROB_BACKFIRE_RATE:
            fine = random.randint(50, 200)
            await add_coins(ctx.author.id, -min(fine, robber["balance"]))
            await ctx.send(f"got caught lmaooo, {member.display_name} saw you and you lost **{fine:,}** coins")
            return

        if roll < config.ROB_SUCCESS_RATE + config.ROB_BACKFIRE_RATE:
            steal_pct = random.uniform(config.ROB_STEAL_MIN, config.ROB_STEAL_MAX)
            stolen = int(victim["balance"] * steal_pct)
            stolen = max(1, stolen)
            await add_coins(member.id, -stolen)
            await add_coins(ctx.author.id, stolen)
            await db.execute(
                "UPDATE users SET rob_successes = rob_successes + 1 WHERE user_id = $1", ctx.author.id
            )
            rob_count = await db.fetchval("SELECT rob_successes FROM users WHERE user_id = $1", ctx.author.id)
            if rob_count >= 5:
                await check_achievement(ctx.author.id, "rob_5")
            await ctx.send(f"got away with **{stolen:,}** coins from {member.display_name}")
        else:
            await ctx.send(f"fumbled it completely, {member.display_name} saw everything and you got nothing")

    @commands.command(name="marry")
    async def marry_cmd(self, ctx, member: discord.Member):
        """propose to another user"""
        if member.id == ctx.author.id:
            await ctx.send("can't marry yourself")
            return
        if member.bot:
            await ctx.send("bots can't get married")
            return
        await ensure_user(ctx.author.id, str(ctx.author))
        await ensure_user(member.id, str(member))

        existing = await db.fetchrow(
            "SELECT 1 FROM marriages WHERE user1_id = $1 OR user2_id = $1",
            ctx.author.id,
        )
        if existing:
            await ctx.send("you're already married, sort that out first")
            return
        existing2 = await db.fetchrow(
            "SELECT 1 FROM marriages WHERE user1_id = $1 OR user2_id = $1",
            member.id,
        )
        if existing2:
            await ctx.send(f"{member.display_name} is already taken")
            return

        await ctx.send(f"{member.mention} got a proposal from {ctx.author.display_name}, type `yes` to accept or `no` to reject, 30 seconds")

        def check(m):
            return m.author.id == member.id and m.channel.id == ctx.channel.id and m.content.lower() in ("yes", "no")

        try:
            response = await self.bot.wait_for("message", timeout=30.0, check=check)
        except Exception:
            await ctx.send("no response, proposal expired")
            return

        if response.content.lower() == "no":
            await ctx.send(f"{member.display_name} said no loll")
            return

        u1, u2 = sorted([ctx.author.id, member.id])
        await db.execute(
            "INSERT INTO marriages (user1_id, user2_id) VALUES ($1, $2) ON CONFLICT DO NOTHING",
            u1, u2,
        )
        await check_achievement(ctx.author.id, "married")
        await check_achievement(member.id, "married")
        await ctx.send(f"congrats {ctx.author.mention} and {member.mention}, you're married now")

    @commands.command(name="divorce")
    async def divorce_cmd(self, ctx):
        """end your marriage"""
        await ensure_user(ctx.author.id, str(ctx.author))
        row = await db.fetchrow(
            "SELECT * FROM marriages WHERE user1_id = $1 OR user2_id = $1", ctx.author.id
        )
        if not row:
            await ctx.send("you're not married")
            return
        await db.execute(
            "DELETE FROM marriages WHERE user1_id = $1 OR user2_id = $1", ctx.author.id
        )
        fine = 200
        bal = (await get_user(ctx.author.id))["balance"]
        await add_coins(ctx.author.id, -min(fine, bal))
        await ctx.send(f"divorce done, cost you **{fine}** coins in legal fees")

    @commands.command(name="rep")
    async def rep_cmd(self, ctx, member: discord.Member):
        """give someone a reputation point, once every 12 hours"""
        if member.id == ctx.author.id:
            await ctx.send("can't rep yourself")
            return
        if member.bot:
            await ctx.send("bots don't need rep")
            return
        await ensure_user(ctx.author.id, str(ctx.author))
        await ensure_user(member.id, str(member))

        cooldown_remaining = await check_cooldown(ctx.author.id, "rep")
        if cooldown_remaining:
            await ctx.send(f"rep cooldown active, wait **{format_seconds(cooldown_remaining)}**")
            return

        await set_cooldown(ctx.author.id, "rep", config.REP_COOLDOWN)
        new_rep = await db.fetchval(
            "UPDATE users SET reputation = reputation + 1, updated_at = NOW() WHERE user_id = $1 RETURNING reputation",
            member.id,
        )
        if new_rep >= 50:
            await check_achievement(member.id, "rep_50")
        await ctx.send(f"{member.display_name} now has **{new_rep}** rep")

    @commands.command(name="cooldowns", aliases=["cd"])
    async def cooldowns_cmd(self, ctx):
        """check all your active cooldowns"""
        await ensure_user(ctx.author.id, str(ctx.author))
        rows = await db.fetch(
            "SELECT command, expires_at FROM cooldowns WHERE user_id = $1 AND expires_at > NOW() ORDER BY expires_at",
            ctx.author.id,
        )
        if not rows:
            await ctx.send("no active cooldowns, you're free")
            return
        now = datetime.now(timezone.utc)
        lines = []
        for row in rows:
            exp = row["expires_at"]
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            rem = int((exp - now).total_seconds())
            lines.append(f"`{row['command']}`: {format_seconds(rem)}")
        await send_response(
            ctx,
            title="active cooldowns",
            description="\n".join(lines),
            plain_text="cooldowns:\n" + "\n".join(lines),
        )


async def setup(bot):
    await bot.add_cog(Social(bot))
