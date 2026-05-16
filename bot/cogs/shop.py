import logging
import math
import random
from datetime import datetime, timezone

import discord
from discord.ext import commands

import config
from utils.embeds import send_response, build_embed
from utils.economy import ensure_user, get_user, add_coins
from database import database as db

log = logging.getLogger("elijah.cogs.shop")

ITEMS_PER_PAGE = 5


class ShopView(discord.ui.View):
    def __init__(self, items, prefix: str, author_id: int):
        super().__init__(timeout=120)
        self.items = items
        self.prefix = prefix
        self.author_id = author_id
        self.current = 0
        self.pages = [items[i:i + ITEMS_PER_PAGE] for i in range(0, len(items), ITEMS_PER_PAGE)]
        self.total_pages = len(self.pages)
        self._update_buttons()

    def _update_buttons(self):
        self.prev_btn.disabled = self.current == 0
        self.next_btn.disabled = self.current >= self.total_pages - 1
        self.page_counter.label = f"{self.current + 1}/{self.total_pages}"

    def _build_embed(self) -> discord.Embed:
        embed = build_embed(
            title=f"shop  page {self.current + 1}/{self.total_pages}",
            description=f"use `{self.prefix}buy <item name>` to purchase",
            footer=f"{len(self.items)} items total",
        )
        for item in self.pages[self.current]:
            dur = f" ({item['duration_hours']}h)" if item["duration_hours"] else " (permanent)"
            embed.add_field(
                name=f"{item['name']}  {item['price']:,} coins",
                value=f"{item['description']}{dur}",
                inline=False,
            )
        return embed

    @discord.ui.button(label="<", style=discord.ButtonStyle.secondary)
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("not your shop", ephemeral=True)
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
            await interaction.response.send_message("not your shop", ephemeral=True)
            return
        self.current += 1
        self._update_buttons()
        await interaction.response.edit_message(embed=self._build_embed(), view=self)

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True


class InventoryView(discord.ui.View):
    def __init__(self, rows, owner_name: str, author_id: int):
        super().__init__(timeout=120)
        self.rows = rows
        self.owner_name = owner_name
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
        now = datetime.now(timezone.utc)
        embed = build_embed(
            title=f"{self.owner_name}'s inventory",
            footer=f"{len(self.rows)} item(s) owned",
        )
        for row in self.pages[self.current]:
            status = "active" if row["is_active"] else "inactive"
            expired = ""
            if row["expires_at"]:
                exp = row["expires_at"]
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=timezone.utc)
                if exp < now:
                    expired = " (expired)"
                    status = "expired"
                else:
                    rem = int((exp - now).total_seconds() / 60)
                    expired = f" ({rem}m left)"
            embed.add_field(
                name=f"{row['name']} x{row['quantity']}{expired}",
                value=f"status: **{status}**",
                inline=False,
            )
        return embed

    @discord.ui.button(label="<", style=discord.ButtonStyle.secondary)
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("not your inventory", ephemeral=True)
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
            await interaction.response.send_message("not your inventory", ephemeral=True)
            return
        self.current += 1
        self._update_buttons()
        await interaction.response.edit_message(embed=self._build_embed(), view=self)

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True


class Shop(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="shop")
    async def shop_cmd(self, ctx):
        """browse the shop"""
        await ensure_user(ctx.author.id, str(ctx.author))
        items = await db.fetch(
            "SELECT * FROM shop_items WHERE is_available = TRUE ORDER BY category, price"
        )
        if not items:
            await ctx.send("shop is empty right now")
            return

        view = ShopView(items, config.PREFIX, ctx.author.id)
        await ctx.send(embed=view._build_embed(), view=view)

    @commands.command(name="buy")
    async def buy_cmd(self, ctx, *, item_name: str):
        """buy an item from the shop by name"""
        await ensure_user(ctx.author.id, str(ctx.author))
        item = await db.fetchrow(
            "SELECT * FROM shop_items WHERE LOWER(name) = LOWER($1) AND is_available = TRUE",
            item_name,
        )
        if not item:
            await ctx.send(f"no item called `{item_name}` in the shop")
            return

        row = await get_user(ctx.author.id)
        if row["balance"] < item["price"]:
            await ctx.send(f"need **{item['price']:,}** coins, you have **{row['balance']:,}**")
            return

        existing = await db.fetchrow(
            "SELECT * FROM inventory WHERE user_id = $1 AND item_id = $2",
            ctx.author.id, item["item_id"],
        )
        if existing and item["duration_hours"] is None:
            await ctx.send(f"you already own **{item['name']}**")
            return

        await add_coins(ctx.author.id, -item["price"])

        expires_at = None
        if item["duration_hours"]:
            from datetime import timedelta
            expires_at = datetime.now(timezone.utc) + timedelta(hours=item["duration_hours"])

        await db.execute(
            """
            INSERT INTO inventory (user_id, item_id, quantity, expires_at)
            VALUES ($1, $2, 1, $3)
            ON CONFLICT (user_id, item_id) DO UPDATE SET quantity = inventory.quantity + 1, expires_at = $3
            """,
            ctx.author.id, item["item_id"], expires_at,
        )
        await send_response(
            ctx,
            title="purchased",
            description=f"bought **{item['name']}** for **{item['price']:,}** coins\nuse `{config.PREFIX}use {item['name']}` to activate it",
            plain_text=f"bought {item['name']} for {item['price']:,} coins",
        )

    @commands.command(name="inventory", aliases=["inv"])
    async def inventory_cmd(self, ctx):
        """check your inventory"""
        await ensure_user(ctx.author.id, str(ctx.author))
        rows = await db.fetch(
            """
            SELECT i.*, s.name, s.description, s.category, s.duration_hours
            FROM inventory i
            JOIN shop_items s ON s.item_id = i.item_id
            WHERE i.user_id = $1
            ORDER BY s.category, s.name
            """,
            ctx.author.id,
        )
        if not rows:
            await ctx.send("your inventory is empty")
            return

        if len(rows) <= 10:
            now = datetime.now(timezone.utc)
            embed = build_embed(title=f"{ctx.author.display_name}'s inventory", footer=f"{len(rows)} item(s)")
            for row in rows:
                status = "active" if row["is_active"] else "inactive"
                expired = ""
                if row["expires_at"]:
                    exp = row["expires_at"]
                    if exp.tzinfo is None:
                        exp = exp.replace(tzinfo=timezone.utc)
                    if exp < now:
                        expired = " (expired)"
                        status = "expired"
                    else:
                        rem = int((exp - now).total_seconds() / 60)
                        expired = f" ({rem}m left)"
                embed.add_field(
                    name=f"{row['name']} x{row['quantity']}{expired}",
                    value=f"status: **{status}**",
                    inline=False,
                )
            await ctx.send(embed=embed)
        else:
            view = InventoryView(rows, ctx.author.display_name, ctx.author.id)
            await ctx.send(embed=view._build_embed(), view=view)

    @commands.command(name="use")
    async def use_cmd(self, ctx, *, item_name: str):
        """activate an item from your inventory"""
        await ensure_user(ctx.author.id, str(ctx.author))
        inv_row = await db.fetchrow(
            """
            SELECT i.*, s.name, s.category, s.effect_value, s.duration_hours
            FROM inventory i
            JOIN shop_items s ON s.item_id = i.item_id
            WHERE i.user_id = $1 AND LOWER(s.name) = LOWER($2) AND i.quantity > 0
            """,
            ctx.author.id, item_name,
        )
        if not inv_row:
            await ctx.send(f"you don't own `{item_name}`")
            return

        category = inv_row["category"]
        name = inv_row["name"]
        effect = float(inv_row["effect_value"] or 0)

        if category == "title":
            await db.execute("UPDATE users SET title = $1, updated_at = NOW() WHERE user_id = $2", name, ctx.author.id)
            await ctx.send(f"title set to **{name}**")

        elif category == "badge":
            await db.execute("UPDATE users SET badge = $1, updated_at = NOW() WHERE user_id = $2", name, ctx.author.id)
            await ctx.send(f"badge set to **{name}**")

        elif category == "background":
            await db.execute("UPDATE users SET background = $1, updated_at = NOW() WHERE user_id = $2", name, ctx.author.id)
            await ctx.send(f"background set to **{name}**")

        elif category == "boost":
            from datetime import timedelta
            expires = datetime.now(timezone.utc) + timedelta(hours=inv_row["duration_hours"] or 24)
            if "xp" in name.lower() or "boost" in name.lower():
                await db.execute("UPDATE users SET xp_boost = $1, updated_at = NOW() WHERE user_id = $2", effect, ctx.author.id)
            elif "luck" in name.lower() or "charm" in name.lower():
                await db.execute("UPDATE users SET gamble_luck_boost = $1, updated_at = NOW() WHERE user_id = $2", effect, ctx.author.id)
            await db.execute(
                "UPDATE inventory SET is_active = TRUE, expires_at = $1 WHERE user_id = $2 AND item_id = $3",
                expires, ctx.author.id, inv_row["item_id"],
            )
            await ctx.send(f"**{name}** activated for **{inv_row['duration_hours']}** hours")

        elif category == "passive":
            await db.execute("UPDATE users SET passive_income_rate = passive_income_rate + $1 WHERE user_id = $2", int(effect), ctx.author.id)
            await db.execute(
                "UPDATE inventory SET is_active = TRUE WHERE user_id = $1 AND item_id = $2",
                ctx.author.id, inv_row["item_id"],
            )
            await ctx.send(f"**{name}** activated, earning **{int(effect)}** extra coins per hour")

        elif category == "prank":
            guild_members = [m for m in ctx.guild.members if not m.bot and m.id != ctx.author.id]
            if guild_members:
                target = random.choice(guild_members)
                stolen = int(effect)
                target_bal = (await get_user(target.id))["balance"] if await get_user(target.id) else 0
                await add_coins(target.id, -min(stolen, target_bal))
                await add_coins(ctx.author.id, stolen)
                await ctx.send(f"prank deployed, quietly got **{stolen}** coins from {target.display_name}")
            else:
                await ctx.send("no targets available")
        else:
            await ctx.send(f"**{name}** works automatically")

    @commands.command(name="sell")
    async def sell_cmd(self, ctx, *, item_name: str):
        """sell an item back for half price"""
        await ensure_user(ctx.author.id, str(ctx.author))
        inv_row = await db.fetchrow(
            """
            SELECT i.inventory_id, i.quantity, s.name, s.price, s.item_id
            FROM inventory i
            JOIN shop_items s ON s.item_id = i.item_id
            WHERE i.user_id = $1 AND LOWER(s.name) = LOWER($2)
            """,
            ctx.author.id, item_name,
        )
        if not inv_row or inv_row["quantity"] < 1:
            await ctx.send(f"you don't own `{item_name}`")
            return

        sell_price = inv_row["price"] // 2
        new_qty = inv_row["quantity"] - 1
        if new_qty == 0:
            await db.execute("DELETE FROM inventory WHERE inventory_id = $1", inv_row["inventory_id"])
        else:
            await db.execute(
                "UPDATE inventory SET quantity = $1 WHERE inventory_id = $2",
                new_qty, inv_row["inventory_id"],
            )

        await add_coins(ctx.author.id, sell_price)
        await ctx.send(f"sold **{inv_row['name']}** for **{sell_price:,}** coins (half price)")


async def setup(bot):
    await bot.add_cog(Shop(bot))
