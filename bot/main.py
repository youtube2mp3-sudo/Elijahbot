import asyncio
import logging
import traceback
from datetime import datetime, timezone

import discord
from discord.ext import commands

import config
from utils.logging import setup_logging
from utils.economy import ensure_user, handle_message_reward
from database.database import create_pool, close_pool
from database.migrations import run_migrations

setup_logging()
log = logging.getLogger("elijah.main")

START_TIME = datetime.now(timezone.utc)

COGS = [
    "cogs.core",
    "cogs.economy",
    "cogs.social",
    "cogs.gambling",
    "cogs.games",
    "cogs.shop",
    "cogs.fun",
    "cogs.leaderboards",
    "cogs.voice_rewards",
    "cogs.events",
    "cogs.roleplay",
]


async def get_prefix(bot, message):
    return config.PREFIX


intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True


class Elijah(commands.Bot):
    def __init__(self):
        super().__init__(
            command_prefix=get_prefix,
            intents=intents,
            help_command=None,
            case_insensitive=True,
        )
        self.start_time = START_TIME

    async def setup_hook(self):
        log.info("Connecting to database...")
        await create_pool()
        log.info("Running migrations...")
        await run_migrations()
        log.info("Loading cogs...")
        for cog in COGS:
            try:
                await self.load_extension(cog)
                log.info("Loaded: %s", cog)
            except Exception as e:
                log.error("Failed to load %s: %s", cog, e)
                traceback.print_exc()

    async def on_ready(self):
        log.info("=" * 50)
        log.info("ELIJAH IS ONLINE")
        log.info("Logged in as: %s (%s)", self.user, self.user.id)
        log.info("Guilds: %d", len(self.guilds))
        log.info("Prefix: %s", config.PREFIX)
        log.info("=" * 50)
        await self.change_presence(
            activity=discord.Game(name=f"{config.PREFIX}help | Causing chaos since now")
        )

    async def on_message(self, message: discord.Message):
        if message.author.bot:
            return
        if not message.guild:
            return
        await ensure_user(message.author.id, str(message.author))
        await handle_message_reward(message.author.id, str(message.author))
        await self.process_commands(message)

    async def on_voice_state_update(self, member, before, after):
        cog = self.get_cog("VoiceRewards")
        if cog:
            await cog.handle_voice_update(member, before, after)

    async def on_command(self, ctx: commands.Context):
        log.info("[CMD] %s used %s%s in #%s", ctx.author, config.PREFIX, ctx.command, ctx.channel)

    async def on_command_error(self, ctx: commands.Context, error):
        if isinstance(error, commands.CommandNotFound):
            return
        if isinstance(error, commands.MissingRequiredArgument):
            await ctx.send(f"you forgot something. try `{config.PREFIX}help {ctx.command}`")
            return
        if isinstance(error, commands.BadArgument):
            await ctx.send("that argument didn't work, try again with something valid")
            return
        if isinstance(error, commands.CommandOnCooldown):
            await ctx.send(f"slow down, try again in **{error.retry_after:.1f}s**")
            return
        if isinstance(error, commands.CheckFailure):
            await ctx.send(str(error))
            return
        if isinstance(error, commands.MemberNotFound):
            await ctx.send("couldn't find that user")
            return
        log.error("Unhandled error in %s: %s", ctx.command, error, exc_info=error)
        await ctx.send("something broke on my end, impressive")

    async def close(self):
        log.info("Elijah shutting down...")
        await close_pool()
        await super().close()


async def main():
    bot = Elijah()
    async with bot:
        await bot.start(config.TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
