import logging
import math

import discord
from discord.ext import commands

from utils.embeds import build_embed
from utils.economy import ensure_user
from database import database as db

log = logging.getLogger("elijah.cogs.leaderboards")

CATEGORIES = {
    "coins": ("balance", "Coins", lambda r: f"{r['balance']:,} coins"),
    "voice": ("voice_minutes", "Voice Activity", lambda r: f"{r['voice_minutes']:,} minutes"),
    "wins": ("duel_wins", "Duel Wins", lambda r: f"{r['duel_wins']} wins"),
    "gambling": ("gambling_wins", "Gambling Wins", lambda r: f"{r['gambling_wins']} wins"),
    "rep": ("reputation", "Reputation", lambda r: f"{r['reputation']} rep"),
}

ENTRIES_PER_PAGE = 10


class LeaderboardView(discord.ui.View):
    def __init__(self, rows, label: str, fmt, author_rank, author_id: int):
        super().__init__(timeout=120)
        self.rows = rows
        self.label = label
        self.fmt = fmt
        self.author_rank = author_rank
        self.author_id = author_id
        self.current = 0
        self.pages = [rows[i:i + ENTRIES_PER_PAGE] for i in range(0, len(rows), ENTRIES_PER_PAGE)]
        self.total_pages = len(self.pages)
        self._update_buttons()

    def _update_buttons(self):
        self.prev_btn.disabled = self.current == 0
        self.next_btn.disabled = self.current >= self.total_pages - 1
        self.page_counter.label = f"{self.current + 1}/{self.total_pages}"

    def _build_embed(self) -> discord.Embed:
        medals = {1: "1st", 2: "2nd", 3: "3rd"}
        offset = self.current * ENTRIES_PER_PAGE
        lines = []
        for i, row in enumerate(self.pages[self.current], offset + 1):
            medal = medals.get(i, f"{i}th")
            name = row["username"] or f"User {row['user_id']}"
            lines.append(f"**{medal}.** {name}  {self.fmt(row)}")
        return build_embed(
            title=f"leaderboard  {self.label}",
            description="\n".join(lines),
            footer=f"your rank: #{self.author_rank}",
        )

    @discord.ui.button(label="<", style=discord.ButtonStyle.secondary)
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("not your leaderboard", ephemeral=True)
            return
        self.current -= 1
        self._update_buttons()
        await interaction.response.edit_message(embed=self._build_embed(), view=self)

    @discord.ui.button(label="1/1", style=discord.ButtonStyle.secondary, disabled=True)
    async def page_counter(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()

    @discord.ui.button(label=">", style=discord.ButtonStyle.secondary)
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("not your leaderboard", ephemeral=True)
            return
        self.current += 1
        self._update_buttons()
        await interaction.response.edit_message(embed=self._build_embed(), view=self)

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True


class AchievementsView(discord.ui.View):
    def __init__(self, rows, target_name: str, total: int, author_id: int):
        super().__init__(timeout=120)
        self.rows = rows
        self.target_name = target_name
        self.total = total
        self.author_id = author_id
        self.current = 0
        self.pages = [rows[i:i + 10] for i in range(0, len(rows), 10)]
        self.total_pages = len(self.pages)
        self._update_buttons()

    def _update_buttons(self):
        self.prev_btn.disabled = self.current == 0
        self.next_btn.disabled = self.current >= self.total_pages - 1
        self.page_counter.label = f"{self.current + 1}/{self.total_pages}"

    def _build_embed(self) -> discord.Embed:
        lines = [
            f"**{r['name']}**  {r['description']} (+{r['reward_coins']:,} coins)"
            for r in self.pages[self.current]
        ]
        return build_embed(
            title=f"{self.target_name}'s achievements",
            description="\n".join(lines),
            footer=f"{len(self.rows)}/{self.total} unlocked",
        )

    @discord.ui.button(label="<", style=discord.ButtonStyle.secondary)
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("not yours", ephemeral=True)
            return
        self.current -= 1
        self._update_buttons()
        await interaction.response.edit_message(embed=self._build_embed(), view=self)

    @discord.ui.button(label="1/1", style=discord.ButtonStyle.secondary, disabled=True)
    async def page_counter(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()

    @discord.ui.button(label=">", style=discord.ButtonStyle.secondary)
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("not yours", ephemeral=True)
            return
        self.current += 1
        self._update_buttons()
        await interaction.response.edit_message(embed=self._build_embed(), view=self)

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True


class Leaderboards(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="leaderboard", aliases=["lb", "top"])
    async def leaderboard_cmd(self, ctx, category: str = "coins"):
        """show server leaderboards, categories: coins, voice, wins, gambling, rep"""
        await ensure_user(ctx.author.id, str(ctx.author))
        category = category.lower()
        if category not in CATEGORIES:
            valid = ", ".join(f"`{k}`" for k in CATEGORIES)
            await ctx.send(f"invalid category, choose from {valid}")
            return

        col, label, fmt = CATEGORIES[category]

        rows = await db.fetch(
            f"SELECT user_id, username, balance, voice_minutes, duel_wins, gambling_wins, reputation FROM users ORDER BY {col} DESC"
        )

        if not rows:
            await ctx.send("no data yet")
            return

        author_rank_row = await db.fetchrow(
            f"SELECT COUNT(*) + 1 AS rank FROM users WHERE {col} > (SELECT {col} FROM users WHERE user_id = $1)",
            ctx.author.id,
        )
        author_rank = author_rank_row["rank"] if author_rank_row else "?"

        view = LeaderboardView(rows, label, fmt, author_rank, ctx.author.id)
        await ctx.send(embed=view._build_embed(), view=view)

    @commands.command(name="achievements", aliases=["achs"])
    async def achievements_cmd(self, ctx, member: discord.Member = None):
        """view unlocked achievements"""
        target = member or ctx.author
        await ensure_user(target.id, str(target))
        rows = await db.fetch(
            """
            SELECT a.name, a.description, a.reward_coins, ua.unlocked_at
            FROM user_achievements ua
            JOIN achievements a ON a.achievement_id = ua.achievement_id
            WHERE ua.user_id = $1
            ORDER BY ua.unlocked_at DESC
            """,
            target.id,
        )
        if not rows:
            await ctx.send(f"{target.display_name} hasn't unlocked any achievements yet")
            return

        total = await db.fetchval("SELECT COUNT(*) FROM achievements")

        if len(rows) <= 10:
            lines = [f"**{r['name']}**  {r['description']} (+{r['reward_coins']:,} coins)" for r in rows]
            embed = build_embed(
                title=f"{target.display_name}'s achievements",
                description="\n".join(lines),
                footer=f"{len(rows)}/{total} unlocked",
            )
            await ctx.send(embed=embed)
        else:
            view = AchievementsView(rows, target.display_name, total, ctx.author.id)
            await ctx.send(embed=view._build_embed(), view=view)


async def setup(bot):
    await bot.add_cog(Leaderboards(bot))
