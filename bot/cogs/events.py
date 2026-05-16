import logging
import random
import asyncio

import discord
from discord.ext import commands
from discord.ext import tasks

import config
from utils.embeds import build_embed
from utils.economy import ensure_user, add_coins, add_xp
from utils.checks import is_owner
from database import database as db

log = logging.getLogger("elijah.cogs.events")

EVENT_TYPES = [
    "treasure_drop",
    "coin_storm",
    "mystery_reward",
    "trivia_event",
    "reaction_race",
]

TREASURE_MESSAGES = [
    "a mysterious chest just washed ashore in general chat, first to type `grab` gets the coins",
    "elijah found a briefcase full of coins in the archives, type `grab` to claim it before it disappears",
    "a treasure drone malfunctioned and dropped its cargo here, type `grab` while you can",
]

STORM_MESSAGES = [
    "COIN STORM, react with any emoji on this message within 20 seconds to grab coins",
    "the sky opened up and it's raining coins, react to this message within 20 seconds",
    "unprecedented financial weather event happening right now, react within 20 seconds",
]

MYSTERY_MESSAGES = [
    "a mystery envelope just appeared, first person to type `open` gets what's inside",
    "elijah dropped a sealed box in the chat, type `open` to claim the contents",
]

TRIVIA_EVENT_QA = [
    ("What is 7 times 8?", "56"),
    ("What color is the sky on a clear day?", "blue"),
    ("How many days are in a week?", "7"),
    ("What is the first letter of the alphabet?", "a"),
    ("What is 100 divided by 4?", "25"),
    ("How many hours are in a day?", "24"),
    ("What is the opposite of hot?", "cold"),
    ("What is 5 plus 5?", "10"),
]


class Events(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.event_task.start()

    def cog_unload(self):
        self.event_task.cancel()

    @tasks.loop(seconds=config.EVENT_MIN_INTERVAL)
    async def event_task(self):
        delay = random.randint(0, config.EVENT_MAX_INTERVAL - config.EVENT_MIN_INTERVAL)
        await asyncio.sleep(delay)
        await self.trigger_random_event()

    @event_task.before_loop
    async def before_event_task(self):
        await self.bot.wait_until_ready()
        await asyncio.sleep(300)

    async def trigger_random_event(self):
        channel = self.bot.get_channel(config.GENERAL_CHAT_ID)
        if not channel:
            log.warning("General chat channel not found: %s", config.GENERAL_CHAT_ID)
            return

        event_type = random.choice(EVENT_TYPES)
        log.info("Triggering event: %s", event_type)

        try:
            if event_type == "treasure_drop":
                await self._run_treasure_drop(channel)
            elif event_type == "coin_storm":
                await self._run_coin_storm(channel)
            elif event_type == "mystery_reward":
                await self._run_mystery_reward(channel)
            elif event_type == "trivia_event":
                await self._run_trivia_event(channel)
            elif event_type == "reaction_race":
                await self._run_reaction_race(channel)
        except Exception as e:
            log.error("Event %s failed: %s", event_type, e)

    async def _run_treasure_drop(self, channel: discord.TextChannel):
        reward = random.randint(200, 1000)
        embed = build_embed(
            title="TREASURE DROP",
            description=f"{random.choice(TREASURE_MESSAGES)}\n\nreward: **{reward:,}** coins",
        )
        await channel.send(embed=embed)

        def check(m):
            return m.channel.id == channel.id and m.content.lower() == "grab" and not m.author.bot

        try:
            response = await self.bot.wait_for("message", timeout=60.0, check=check)
        except asyncio.TimeoutError:
            await channel.send("nobody grabbed it, sinks back into the void")
            return

        await ensure_user(response.author.id, str(response.author))
        await add_coins(response.author.id, reward)
        await db.execute(
            "INSERT INTO event_history (event_type, winner_id, reward_coins, participants) VALUES ($1, $2, $3, $4)",
            "treasure_drop", response.author.id, reward, 1,
        )
        await channel.send(f"{response.author.mention} grabbed it and got **{reward:,}** coins")

    async def _run_coin_storm(self, channel: discord.TextChannel):
        reward_per = random.randint(50, 200)
        embed = build_embed(
            title="COIN STORM",
            description=f"{random.choice(STORM_MESSAGES)}\n\nreward: **{reward_per:,}** coins per person",
        )
        msg = await channel.send(embed=embed)
        await msg.add_reaction("⚡")

        await asyncio.sleep(20)

        msg = await channel.fetch_message(msg.id)
        reactors = set()
        for reaction in msg.reactions:
            async for user in reaction.users():
                if not user.bot:
                    reactors.add(user)

        if not reactors:
            await channel.send("nobody reacted, coins evaporate")
            return

        for user in reactors:
            await ensure_user(user.id, str(user))
            await add_coins(user.id, reward_per)

        await db.execute(
            "INSERT INTO event_history (event_type, reward_coins, participants) VALUES ($1, $2, $3)",
            "coin_storm", reward_per * len(reactors), len(reactors),
        )
        await channel.send(f"coin storm ended, **{len(reactors)}** people got **{reward_per:,}** coins each")

    async def _run_mystery_reward(self, channel: discord.TextChannel):
        reward = random.choice([0, 0, 50, 100, 100, 250, 500, 1000, 5000])
        embed = build_embed(
            title="MYSTERY BOX",
            description=random.choice(MYSTERY_MESSAGES),
        )
        await channel.send(embed=embed)

        def check(m):
            return m.channel.id == channel.id and m.content.lower() == "open" and not m.author.bot

        try:
            response = await self.bot.wait_for("message", timeout=45.0, check=check)
        except asyncio.TimeoutError:
            await channel.send("mystery box vanished unclaimed")
            return

        await ensure_user(response.author.id, str(response.author))
        if reward == 0:
            await channel.send(f"{response.author.mention} opened it and it was empty lol")
        else:
            await add_coins(response.author.id, reward)
            await channel.send(f"{response.author.mention} opened it and found **{reward:,}** coins")

        await db.execute(
            "INSERT INTO event_history (event_type, winner_id, reward_coins, participants) VALUES ($1, $2, $3, $4)",
            "mystery_reward", response.author.id, reward, 1,
        )

    async def _run_trivia_event(self, channel: discord.TextChannel):
        question, answer = random.choice(TRIVIA_EVENT_QA)
        reward = random.randint(150, 400)
        embed = build_embed(
            title="EVENT TRIVIA",
            description=f"**{question}**\n\nfirst correct answer wins **{reward:,}** coins, 30 seconds",
        )
        await channel.send(embed=embed)

        def check(m):
            return m.channel.id == channel.id and not m.author.bot and m.content.lower().strip() == answer.lower()

        try:
            response = await self.bot.wait_for("message", timeout=30.0, check=check)
        except asyncio.TimeoutError:
            await channel.send(f"time's up, answer was **{answer}**")
            return

        await ensure_user(response.author.id, str(response.author))
        await add_coins(response.author.id, reward)
        await db.execute(
            "INSERT INTO event_history (event_type, winner_id, reward_coins, participants) VALUES ($1, $2, $3, $4)",
            "trivia_event", response.author.id, reward, 1,
        )
        await channel.send(f"{response.author.mention} got it, answer was **{answer}**, they win **{reward:,}** coins")

    async def _run_reaction_race(self, channel: discord.TextChannel):
        reward = random.randint(100, 500)
        embed = build_embed(
            title="REACTION RACE",
            description=f"first person to react wins **{reward:,}** coins, go",
        )
        msg = await channel.send(embed=embed)

        def check(reaction, user):
            return reaction.message.id == msg.id and not user.bot

        try:
            reaction, user = await self.bot.wait_for("reaction_add", timeout=30.0, check=check)
        except asyncio.TimeoutError:
            await channel.send("nobody reacted, coins gone")
            return

        await ensure_user(user.id, str(user))
        await add_coins(user.id, reward)
        await db.execute(
            "INSERT INTO event_history (event_type, winner_id, reward_coins, participants) VALUES ($1, $2, $3, $4)",
            "reaction_race", user.id, reward, 1,
        )
        await channel.send(f"{user.mention} wins the reaction race and gets **{reward:,}** coins")

    @commands.command(name="reload", hidden=True)
    @is_owner()
    async def reload_cmd(self, ctx, cog: str = None):
        """[ADMIN] reload a cog or all cogs"""
        if cog:
            try:
                await self.bot.reload_extension(f"cogs.{cog}")
                await ctx.send(f"reloaded `cogs.{cog}`")
            except Exception as e:
                await ctx.send(f"failed to reload `cogs.{cog}`: {e}")
        else:
            success, fail = [], []
            for ext in list(self.bot.extensions.keys()):
                try:
                    await self.bot.reload_extension(ext)
                    success.append(ext)
                except Exception as e:
                    fail.append(f"{ext}: {e}")
            msg = f"reloaded {len(success)} cog(s)"
            if fail:
                msg += "\nfailed: " + ", ".join(fail)
            await ctx.send(msg)

    @commands.command(name="shutdown", hidden=True)
    @is_owner()
    async def shutdown_cmd(self, ctx):
        """[ADMIN] shut down the bot"""
        await ctx.send("going offline")
        await self.bot.close()


async def setup(bot):
    await bot.add_cog(Events(bot))
