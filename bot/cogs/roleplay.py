import logging
import aiohttp

import discord
from discord.ext import commands

from utils.embeds import build_embed

log = logging.getLogger("elijah.cogs.roleplay")

WAIFU_API = "https://api.waifu.im/images"

ACTIONS = {
    "hug": ("hug", "{user} hugs {target}"),
    "pat": ("pat", "{user} pats {target}"),
    "kiss": ("kiss", "{user} kisses {target}"),
    "cuddle": ("cuddle", "{user} cuddles with {target}"),
    "poke": ("poke", "{user} pokes {target}"),
    "wave": ("wave", "{user} waves at {target}"),
    "nom": ("nom", "{user} noms on {target}"),
    "bite": ("bite", "{user} bites {target}"),
    "wink": ("wink", "{user} winks at {target}"),
    "blush": ("blush", "{user} is blushing at {target}"),
    "cry": ("cry", "{user} is crying"),
    "dance": ("dance", "{user} dances"),
    "smile": ("smile", "{user} smiles at {target}"),
    "highfive": ("highfive", "{user} high fives {target}"),
    "handhold": ("handhold", "{user} holds hands with {target}"),
    "slap": ("slap", "{user} slaps {target}"),
    "bonk": ("bonk", "{user} bonks {target}"),
    "yeet": ("yeet", "{user} yeets {target}"),
    "glomp": ("glomp", "{user} glomps {target}"),
}

SOLO_ACTIONS = {"cry", "dance", "blush", "smile", "wink"}
WAIFU_ONLY_ACTIONS = {"waifu", "maid", "neko"}


async def fetch_waifu_image(tag: str) -> str | None:
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                WAIFU_API,
                params={"IncludedTags": tag, "IsNsfw": "False"},
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
                items = data.get("items", [])
                if not items:
                    return None
                return items[0]["url"]
    except Exception as e:
        log.error("WaifuPics fetch failed for tag %s: %s", tag, e)
        return None


def make_action_command(action_name: str, tag: str, caption_template: str):
    is_solo = action_name in SOLO_ACTIONS

    if is_solo:
        @commands.command(name=action_name)
        async def cmd(self, ctx):
            image_url = await fetch_waifu_image(tag)
            if not image_url:
                await ctx.send("couldn't fetch an image right now, try again")
                return
            caption = caption_template.format(user=ctx.author.display_name, target="")
            embed = build_embed(description=caption.strip(), image=image_url)
            await ctx.send(embed=embed)
    else:
        @commands.command(name=action_name)
        async def cmd(self, ctx, member: discord.Member = None):
            target = member or ctx.author
            image_url = await fetch_waifu_image(tag)
            if not image_url:
                await ctx.send("couldn't fetch an image right now, try again")
                return
            caption = caption_template.format(
                user=ctx.author.display_name,
                target=target.display_name,
            )
            embed = build_embed(description=caption, image=image_url)
            await ctx.send(embed=embed)

    cmd.__name__ = action_name
    cmd.help = caption_template.replace("{user}", "you").replace("{target}", "someone")
    return cmd


class Roleplay(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="waifu")
    async def waifu_cmd(self, ctx):
        """get a random waifu image"""
        url = await fetch_waifu_image("waifu")
        if not url:
            await ctx.send("couldn't fetch one right now")
            return
        embed = build_embed(description="here's your waifu", image=url)
        await ctx.send(embed=embed)

    @commands.command(name="neko")
    async def neko_cmd(self, ctx):
        """get a random neko image"""
        url = await fetch_waifu_image("neko")
        if not url:
            await ctx.send("couldn't fetch one right now")
            return
        embed = build_embed(description="neko", image=url)
        await ctx.send(embed=embed)

    @commands.command(name="maid")
    async def maid_cmd(self, ctx):
        """get a random maid image"""
        url = await fetch_waifu_image("maid")
        if not url:
            await ctx.send("couldn't fetch one right now")
            return
        embed = build_embed(description="maid", image=url)
        await ctx.send(embed=embed)

    @commands.command(name="hug")
    async def hug_cmd(self, ctx, member: discord.Member = None):
        """hug someone"""
        target = member or ctx.author
        url = await fetch_waifu_image("hug")
        if not url:
            await ctx.send("couldn't fetch an image right now")
            return
        embed = build_embed(
            description=f"{ctx.author.display_name} hugs {target.display_name}",
            image=url,
        )
        await ctx.send(embed=embed)

    @commands.command(name="pat")
    async def pat_cmd(self, ctx, member: discord.Member = None):
        """pat someone"""
        target = member or ctx.author
        url = await fetch_waifu_image("pat")
        if not url:
            await ctx.send("couldn't fetch an image right now")
            return
        embed = build_embed(
            description=f"{ctx.author.display_name} pats {target.display_name}",
            image=url,
        )
        await ctx.send(embed=embed)

    @commands.command(name="kiss")
    async def kiss_cmd(self, ctx, member: discord.Member = None):
        """kiss someone"""
        target = member or ctx.author
        url = await fetch_waifu_image("kiss")
        if not url:
            await ctx.send("couldn't fetch an image right now")
            return
        embed = build_embed(
            description=f"{ctx.author.display_name} kisses {target.display_name}",
            image=url,
        )
        await ctx.send(embed=embed)

    @commands.command(name="cuddle")
    async def cuddle_cmd(self, ctx, member: discord.Member = None):
        """cuddle with someone"""
        target = member or ctx.author
        url = await fetch_waifu_image("cuddle")
        if not url:
            await ctx.send("couldn't fetch an image right now")
            return
        embed = build_embed(
            description=f"{ctx.author.display_name} cuddles with {target.display_name}",
            image=url,
        )
        await ctx.send(embed=embed)

    @commands.command(name="poke")
    async def poke_cmd(self, ctx, member: discord.Member = None):
        """poke someone"""
        target = member or ctx.author
        url = await fetch_waifu_image("poke")
        if not url:
            await ctx.send("couldn't fetch an image right now")
            return
        embed = build_embed(
            description=f"{ctx.author.display_name} pokes {target.display_name}",
            image=url,
        )
        await ctx.send(embed=embed)

    @commands.command(name="wave")
    async def wave_cmd(self, ctx, member: discord.Member = None):
        """wave at someone"""
        target = member or ctx.author
        url = await fetch_waifu_image("wave")
        if not url:
            await ctx.send("couldn't fetch an image right now")
            return
        embed = build_embed(
            description=f"{ctx.author.display_name} waves at {target.display_name}",
            image=url,
        )
        await ctx.send(embed=embed)

    @commands.command(name="cry")
    async def cry_cmd(self, ctx):
        """cry"""
        url = await fetch_waifu_image("cry")
        if not url:
            await ctx.send("couldn't fetch an image right now")
            return
        embed = build_embed(
            description=f"{ctx.author.display_name} is crying",
            image=url,
        )
        await ctx.send(embed=embed)

    @commands.command(name="dance")
    async def dance_cmd(self, ctx):
        """dance"""
        url = await fetch_waifu_image("dance")
        if not url:
            await ctx.send("couldn't fetch an image right now")
            return
        embed = build_embed(
            description=f"{ctx.author.display_name} is dancing",
            image=url,
        )
        await ctx.send(embed=embed)

    @commands.command(name="blush")
    async def blush_cmd(self, ctx):
        """blush"""
        url = await fetch_waifu_image("blush")
        if not url:
            await ctx.send("couldn't fetch an image right now")
            return
        embed = build_embed(
            description=f"{ctx.author.display_name} is blushing",
            image=url,
        )
        await ctx.send(embed=embed)

    @commands.command(name="smile")
    async def smile_cmd(self, ctx, member: discord.Member = None):
        """smile at someone"""
        target = member or ctx.author
        url = await fetch_waifu_image("smile")
        if not url:
            await ctx.send("couldn't fetch an image right now")
            return
        embed = build_embed(
            description=f"{ctx.author.display_name} smiles at {target.display_name}",
            image=url,
        )
        await ctx.send(embed=embed)

    @commands.command(name="highfive")
    async def highfive_cmd(self, ctx, member: discord.Member = None):
        """high five someone"""
        target = member or ctx.author
        url = await fetch_waifu_image("highfive")
        if not url:
            await ctx.send("couldn't fetch an image right now")
            return
        embed = build_embed(
            description=f"{ctx.author.display_name} high fives {target.display_name}",
            image=url,
        )
        await ctx.send(embed=embed)

    @commands.command(name="handhold")
    async def handhold_cmd(self, ctx, member: discord.Member = None):
        """hold hands with someone"""
        target = member or ctx.author
        url = await fetch_waifu_image("handhold")
        if not url:
            await ctx.send("couldn't fetch an image right now")
            return
        embed = build_embed(
            description=f"{ctx.author.display_name} holds hands with {target.display_name}",
            image=url,
        )
        await ctx.send(embed=embed)

    @commands.command(name="nom")
    async def nom_cmd(self, ctx, member: discord.Member = None):
        """nom on someone"""
        target = member or ctx.author
        url = await fetch_waifu_image("nom")
        if not url:
            await ctx.send("couldn't fetch an image right now")
            return
        embed = build_embed(
            description=f"{ctx.author.display_name} noms on {target.display_name}",
            image=url,
        )
        await ctx.send(embed=embed)

    @commands.command(name="bite")
    async def bite_cmd(self, ctx, member: discord.Member = None):
        """bite someone"""
        target = member or ctx.author
        url = await fetch_waifu_image("bite")
        if not url:
            await ctx.send("couldn't fetch an image right now")
            return
        embed = build_embed(
            description=f"{ctx.author.display_name} bites {target.display_name}",
            image=url,
        )
        await ctx.send(embed=embed)

    @commands.command(name="wink")
    async def wink_cmd(self, ctx, member: discord.Member = None):
        """wink at someone"""
        target = member or ctx.author
        url = await fetch_waifu_image("wink")
        if not url:
            await ctx.send("couldn't fetch an image right now")
            return
        embed = build_embed(
            description=f"{ctx.author.display_name} winks at {target.display_name}",
            image=url,
        )
        await ctx.send(embed=embed)

    @commands.command(name="glomp")
    async def glomp_cmd(self, ctx, member: discord.Member = None):
        """glomp someone"""
        target = member or ctx.author
        url = await fetch_waifu_image("glomp")
        if not url:
            await ctx.send("couldn't fetch an image right now")
            return
        embed = build_embed(
            description=f"{ctx.author.display_name} glomps {target.display_name}",
            image=url,
        )
        await ctx.send(embed=embed)

    @commands.command(name="yeet")
    async def yeet_cmd(self, ctx, member: discord.Member = None):
        """yeet someone"""
        target = member or ctx.author
        url = await fetch_waifu_image("yeet")
        if not url:
            await ctx.send("couldn't fetch an image right now")
            return
        embed = build_embed(
            description=f"{ctx.author.display_name} yeets {target.display_name}",
            image=url,
        )
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(Roleplay(bot))
