import discord
from discord.ext import commands
from config import OWNER_ID


def is_owner():
    async def predicate(ctx: commands.Context) -> bool:
        if ctx.author.id != OWNER_ID:
            raise commands.CheckFailure("that's an owner only command")
        return True
    return commands.check(predicate)


def not_bot():
    async def predicate(ctx: commands.Context) -> bool:
        if ctx.author.bot:
            return False
        return True
    return commands.check(predicate)
