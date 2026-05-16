import logging
from datetime import datetime, timezone

import discord
from discord.ext import commands

import config
from utils.embeds import send_response, build_embed, set_embed_color, load_embed_color
from utils.economy import ensure_user
from utils.checks import is_owner
from database import database as db

log = logging.getLogger("elijah.cogs.core")

ITEMS_PER_PAGE = 6


class HelpView(discord.ui.View):
    def __init__(self, pages: list[discord.Embed], author_id: int):
        super().__init__(timeout=120)
        self.pages = pages
        self.current = 0
        self.author_id = author_id
        self._update_buttons()

    def _update_buttons(self):
        self.prev_btn.disabled = self.current == 0
        self.next_btn.disabled = self.current >= len(self.pages) - 1
        self.page_counter.label = f"{self.current + 1}/{len(self.pages)}"

    @discord.ui.button(label="<", style=discord.ButtonStyle.secondary)
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("not your help menu", ephemeral=True)
            return
        self.current -= 1
        self._update_buttons()
        await interaction.response.edit_message(embed=self.pages[self.current], view=self)

    @discord.ui.button(label="1/1", style=discord.ButtonStyle.secondary, disabled=True)
    async def page_counter(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()

    @discord.ui.button(label=">", style=discord.ButtonStyle.secondary)
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("not your help menu", ephemeral=True)
            return
        self.current += 1
        self._update_buttons()
        await interaction.response.edit_message(embed=self.pages[self.current], view=self)

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True


CATEGORY_ORDER = ["Main", "Economy", "Social", "Gambling", "Games", "Shop", "Fun", "Leaderboards", "Roleplay"]

CATEGORY_DESCRIPTIONS = {
    "Main": "core bot stuff, settings, uptime",
    "Economy": "coins, daily, hourly rewards",
    "Social": "profiles, gifting, marriage, rep",
    "Gambling": "all the ways to lose your coins",
    "Games": "trivia, duels, fights and more",
    "Shop": "buy stuff, manage your inventory",
    "Fun": "jokes, roasts, random commands",
    "Leaderboards": "see who's winning at everything",
    "Roleplay": "anime actions with waifu pics",
    "Misc": "miscellaneous commands",
}

COG_NAME_MAP = {
    "Core": "Main",
    "VoiceRewards": "Voice",
    "Events": "Events",
}


class Core(commands.Cog, name="Main"):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="help")
    async def help_cmd(self, ctx, *, command_name: str = None):
        """shows all commands or info about a specific one"""
        await ensure_user(ctx.author.id, str(ctx.author))

        if command_name:
            cmd = self.bot.get_command(command_name.lower())
            if not cmd:
                await ctx.send(f"no command called `{command_name}` found")
                return
            embed = build_embed(
                title=f"{config.PREFIX}{cmd.name}",
                description=cmd.help or "no description",
                fields=[
                    ("usage", f"`{config.PREFIX}{cmd.name} {cmd.signature}`", False),
                    ("aliases", ", ".join(f"`{a}`" for a in cmd.aliases) if cmd.aliases else "none", False),
                ],
            )
            await ctx.send(embed=embed)
            return

        categories: dict[str, list[commands.Command]] = {}
        for cmd in self.bot.commands:
            if cmd.hidden:
                continue
            raw_cog = cmd.cog_name or "Misc"
            cog_name = COG_NAME_MAP.get(raw_cog, raw_cog)
            categories.setdefault(cog_name, []).append(cmd)

        pages: list[discord.Embed] = []

        sorted_cats = []
        for cat in CATEGORY_ORDER:
            if cat in categories:
                sorted_cats.append(cat)
        for cat in sorted(categories.keys()):
            if cat not in sorted_cats:
                sorted_cats.append(cat)

        total_cmds = sum(len(v) for v in categories.values())

        overview = build_embed(
            title="Elijah Command Directory",
            description=f"prefix is `{config.PREFIX}` and there are **{total_cmds}** commands total\nuse `{config.PREFIX}help <command>` for details on any specific one\n\nuse the arrows below to browse by category",
        )
        for cat in sorted_cats:
            desc = CATEGORY_DESCRIPTIONS.get(cat, "")
            count = len(categories[cat])
            overview.add_field(
                name=f"{cat} ({count})",
                value=desc or "\u200b",
                inline=True,
            )
        pages.append(overview)

        for cat in sorted_cats:
            cmds = sorted(categories[cat], key=lambda c: c.name)
            desc = CATEGORY_DESCRIPTIONS.get(cat, "")
            chunks = [cmds[i:i + ITEMS_PER_PAGE] for i in range(0, len(cmds), ITEMS_PER_PAGE)]
            for chunk_idx, chunk in enumerate(chunks):
                page_num = f" ({chunk_idx + 1}/{len(chunks)})" if len(chunks) > 1 else ""
                embed = build_embed(
                    title=f"{cat}{page_num}",
                    description=desc,
                    footer=f"use {config.PREFIX}help <command> for usage details",
                )
                for cmd in chunk:
                    short_help = (cmd.help or "no description").split("\n")[0]
                    aliases = f" ({', '.join(cmd.aliases)})" if cmd.aliases else ""
                    embed.add_field(
                        name=f"`{config.PREFIX}{cmd.name}`{aliases}",
                        value=short_help,
                        inline=False,
                    )
                pages.append(embed)

        view = HelpView(pages, ctx.author.id)
        await ctx.send(embed=pages[0], view=view)

    @commands.command(name="uptime")
    async def uptime_cmd(self, ctx):
        """shows how long the bot has been running"""
        await ensure_user(ctx.author.id, str(ctx.author))
        delta = datetime.now(timezone.utc) - self.bot.start_time
        hours, rem = divmod(int(delta.total_seconds()), 3600)
        minutes, seconds = divmod(rem, 60)
        await send_response(
            ctx,
            title="Uptime",
            description=f"been running for **{hours}h {minutes}m {seconds}s**",
            plain_text=f"uptime: {hours}h {minutes}m {seconds}s",
        )

    @commands.command(name="responses", aliases=["resp"])
    async def responses_cmd(self, ctx, mode: str = None):
        """toggle between embed (e) and plain text (p) responses"""
        await ensure_user(ctx.author.id, str(ctx.author))
        if mode not in ("e", "p"):
            await ctx.send("give me `e` for embeds or `p` for plain text")
            return
        response_mode = "embed" if mode == "e" else "plain"
        await db.execute(
            """
            INSERT INTO user_preferences (user_id, response_mode, updated_at)
            VALUES ($1, $2, NOW())
            ON CONFLICT (user_id) DO UPDATE SET response_mode = $2, updated_at = NOW()
            """,
            ctx.author.id, response_mode,
        )
        label = "embed" if response_mode == "embed" else "plain text"
        await ctx.send(f"switched to **{label}** mode")

    @commands.command(name="color", hidden=False)
    @is_owner()
    async def color_cmd(self, ctx, hex_color: str):
        """[OWNER] set the embed color for all embeds. e!color #ff0000 or e!color ff0000"""
        hex_clean = hex_color.lstrip("#").strip()
        if len(hex_clean) != 6:
            await ctx.send("give me a valid hex color like `#ff0000` or `ff0000`")
            return
        try:
            int(hex_clean, 16)
        except ValueError:
            await ctx.send("that's not a valid hex color")
            return
        await set_embed_color(hex_clean)
        color_int = int(hex_clean, 16)
        embed = build_embed(
            title="embed color updated",
            description=f"all embeds will now use `#{hex_clean.upper()}` as their color",
            color=color_int,
        )
        await ctx.send(embed=embed)


async def setup(bot):
    cog = Core(bot)
    await bot.add_cog(cog)
    await load_embed_color()
