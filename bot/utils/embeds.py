import discord
from config import EMBED_COLOR
from database import database as db

_color_cache: int = EMBED_COLOR


async def load_embed_color() -> None:
    global _color_cache
    row = await db.fetchrow(
        "SELECT value FROM bot_settings WHERE key = 'embed_color'"
    )
    if row:
        try:
            _color_cache = int(row["value"], 16)
        except (ValueError, TypeError):
            _color_cache = EMBED_COLOR


async def get_embed_color() -> int:
    return _color_cache


async def set_embed_color(hex_value: str) -> None:
    global _color_cache
    color_int = int(hex_value.lstrip("#"), 16)
    _color_cache = color_int
    await db.execute(
        """
        INSERT INTO bot_settings (key, value)
        VALUES ('embed_color', $1)
        ON CONFLICT (key) DO UPDATE SET value = $1
        """,
        hex_value.lstrip("#"),
    )


async def get_response_mode(user_id: int) -> str:
    row = await db.fetchrow(
        "SELECT response_mode FROM user_preferences WHERE user_id = $1", user_id
    )
    return row["response_mode"] if row else "embed"


def build_embed(
    title: str = "",
    description: str = "",
    color: int | None = None,
    fields: list[tuple[str, str, bool]] | None = None,
    footer: str | None = None,
    thumbnail: str | None = None,
    image: str | None = None,
) -> discord.Embed:
    if color is None:
        color = _color_cache
    embed = discord.Embed(title=title, description=description, color=color)
    if fields:
        for name, value, inline in fields:
            embed.add_field(name=name, value=value, inline=inline)
    if footer:
        embed.set_footer(text=footer)
    if thumbnail:
        embed.set_thumbnail(url=thumbnail)
    if image:
        embed.set_image(url=image)
    return embed


async def send_response(
    ctx,
    title: str = "",
    description: str = "",
    color: int | None = None,
    fields: list[tuple[str, str, bool]] | None = None,
    footer: str | None = None,
    thumbnail: str | None = None,
    plain_text: str | None = None,
    image: str | None = None,
) -> discord.Message:
    mode = await get_response_mode(ctx.author.id)
    if mode == "plain":
        text = plain_text or description or title
        return await ctx.send(text)
    embed = build_embed(
        title=title,
        description=description,
        color=color,
        fields=fields,
        footer=footer,
        thumbnail=thumbnail,
        image=image,
    )
    return await ctx.send(embed=embed)
