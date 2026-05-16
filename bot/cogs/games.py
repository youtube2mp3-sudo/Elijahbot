import logging
import random
import asyncio

import discord
from discord.ext import commands

import config
from utils.embeds import send_response, build_embed
from utils.economy import ensure_user, get_user, add_coins, add_xp, check_achievement
from database import database as db

log = logging.getLogger("elijah.cogs.games")

TRIVIA_QUESTIONS = [
    ("What is the capital of France?", ["Paris", "London", "Berlin", "Madrid"], "Paris"),
    ("How many sides does a hexagon have?", ["5", "6", "7", "8"], "6"),
    ("What planet is closest to the Sun?", ["Venus", "Earth", "Mercury", "Mars"], "Mercury"),
    ("Who wrote Hamlet?", ["Dickens", "Shakespeare", "Austen", "Twain"], "Shakespeare"),
    ("What is 12 x 12?", ["132", "144", "122", "154"], "144"),
    ("What is the largest ocean?", ["Atlantic", "Indian", "Arctic", "Pacific"], "Pacific"),
    ("How many colors are in a rainbow?", ["5", "6", "7", "8"], "7"),
    ("What gas do plants absorb?", ["Oxygen", "Nitrogen", "CO2", "Hydrogen"], "CO2"),
    ("What is the fastest land animal?", ["Lion", "Horse", "Cheetah", "Leopard"], "Cheetah"),
    ("How many bones in the human body?", ["196", "206", "216", "186"], "206"),
    ("What is the chemical symbol for Gold?", ["Ag", "Fe", "Au", "Gd"], "Au"),
    ("What year did World War 2 end?", ["1943", "1944", "1945", "1946"], "1945"),
    ("What is the square root of 144?", ["10", "11", "12", "13"], "12"),
    ("What country has the most natural lakes?", ["Russia", "USA", "Brazil", "Canada"], "Canada"),
    ("What is the longest river in the world?", ["Amazon", "Congo", "Nile", "Yangtze"], "Nile"),
    ("What is the hardest natural substance?", ["Quartz", "Diamond", "Topaz", "Ruby"], "Diamond"),
    ("Which planet has rings?", ["Jupiter", "Saturn", "Uranus", "All of these"], "All of these"),
    ("How many continents are on Earth?", ["5", "6", "7", "8"], "7"),
    ("What is the speed of light?", ["200,000 km/s", "300,000 km/s", "400,000 km/s", "500,000 km/s"], "300,000 km/s"),
    ("Which element has the symbol H?", ["Helium", "Hydrogen", "Hafnium", "Holmium"], "Hydrogen"),
]

WYR_QUESTIONS = [
    "Would you rather have infinite money but no friends, or infinite friends but no money?",
    "Would you rather be able to fly or be invisible?",
    "Would you rather know when you die or how you die?",
    "Would you rather lose all your memories or never make new ones?",
    "Would you rather be always cold or always hot?",
    "Would you rather speak every language or play every instrument?",
    "Would you rather have no internet for a year or no phone for a year?",
    "Would you rather fight 100 duck-sized horses or 1 horse-sized duck?",
    "Would you rather never sleep or never eat?",
    "Would you rather be famous for something embarrassing or unknown for something great?",
]


class Games(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.active_duels: set[int] = set()

    @commands.command(name="trivia")
    async def trivia_cmd(self, ctx):
        """answer a trivia question and win coins"""
        await ensure_user(ctx.author.id, str(ctx.author))
        question, options, answer = random.choice(TRIVIA_QUESTIONS)
        shuffled = options[:]
        random.shuffle(shuffled)
        letter_map = dict(zip("ABCD", shuffled))
        options_text = "\n".join(f"**{k}:** {v}" for k, v in letter_map.items())
        correct_letter = next(k for k, v in letter_map.items() if v == answer)

        embed = build_embed(
            title="trivia",
            description=f"**{question}**\n\n{options_text}",
            footer="type A, B, C, or D within 15 seconds",
        )
        await ctx.send(embed=embed)

        def check(m):
            return (
                m.author.id == ctx.author.id
                and m.channel.id == ctx.channel.id
                and m.content.upper() in ("A", "B", "C", "D")
            )

        try:
            resp = await self.bot.wait_for("message", timeout=15.0, check=check)
        except asyncio.TimeoutError:
            await ctx.send(f"time's up, answer was **{correct_letter}: {answer}**")
            return

        if resp.content.upper() == correct_letter:
            reward = random.randint(50, 150)
            await add_coins(ctx.author.id, reward)
            await ctx.send(f"correct, answer is **{answer}**, you win **{reward}** coins")
        else:
            given = letter_map[resp.content.upper()]
            await ctx.send(f"wrong, you said **{given}**, answer was **{answer}**")

    @commands.command(name="wouldyourather", aliases=["wyr"])
    async def wyr_cmd(self, ctx):
        """a would you rather question"""
        question = random.choice(WYR_QUESTIONS)
        await send_response(
            ctx,
            title="would you rather",
            description=question,
            plain_text=f"would you rather: {question}",
        )

    @commands.command(name="duel")
    async def duel_cmd(self, ctx, member: discord.Member, amount: int = 0):
        """challenge someone to a best of 3 dice duel"""
        if member.id == ctx.author.id:
            await ctx.send("can't duel yourself")
            return
        if member.bot:
            await ctx.send("bots don't duel")
            return

        await ensure_user(ctx.author.id, str(ctx.author))
        await ensure_user(member.id, str(member))

        if ctx.author.id in self.active_duels:
            await ctx.send("you're already in a duel, finish that one first")
            return

        if amount > 0:
            author_row = await get_user(ctx.author.id)
            member_row = await get_user(member.id)
            if author_row["balance"] < amount:
                await ctx.send(f"you don't have **{amount:,}** coins to bet")
                return
            if member_row["balance"] < amount:
                await ctx.send(f"{member.display_name} can't cover **{amount:,}** coins")
                return

        await ctx.send(
            f"{member.mention}, {ctx.author.display_name} challenges you to a duel"
            + (f" for **{amount:,}** coins" if amount else "")
            + ", type `accept` within 30s"
        )

        def check(m):
            return m.author.id == member.id and m.channel.id == ctx.channel.id and m.content.lower() == "accept"

        try:
            await self.bot.wait_for("message", timeout=30.0, check=check)
        except asyncio.TimeoutError:
            await ctx.send("no response, duel cancelled")
            return

        self.active_duels.add(ctx.author.id)
        self.active_duels.add(member.id)

        if amount > 0:
            await add_coins(ctx.author.id, -amount)
            await add_coins(member.id, -amount)

        author_wins = 0
        member_wins = 0

        for rnd in range(1, 4):
            await ctx.send(f"round {rnd}...")
            await asyncio.sleep(1)
            r1 = random.randint(1, 20)
            r2 = random.randint(1, 20)
            if r1 > r2:
                author_wins += 1
                await ctx.send(f"{ctx.author.display_name} rolls **{r1}** vs {member.display_name}'s **{r2}**, point to {ctx.author.display_name} ({author_wins}-{member_wins})")
            elif r2 > r1:
                member_wins += 1
                await ctx.send(f"{ctx.author.display_name} rolls **{r1}** vs {member.display_name}'s **{r2}**, point to {member.display_name} ({author_wins}-{member_wins})")
            else:
                await ctx.send(f"both roll **{r1}**, tie round")
            if author_wins == 2 or member_wins == 2:
                break
            await asyncio.sleep(1.5)

        self.active_duels.discard(ctx.author.id)
        self.active_duels.discard(member.id)

        if author_wins > member_wins:
            winner, loser = ctx.author, member
        elif member_wins > author_wins:
            winner, loser = member, ctx.author
        else:
            if amount > 0:
                await add_coins(ctx.author.id, amount)
                await add_coins(member.id, amount)
            await ctx.send("tie, nobody wins nothing, coins returned")
            return

        await db.execute(
            "UPDATE users SET duel_wins = duel_wins + 1, updated_at = NOW() WHERE user_id = $1", winner.id
        )
        await db.execute(
            "UPDATE users SET duel_losses = duel_losses + 1, updated_at = NOW() WHERE user_id = $1", loser.id
        )
        await db.execute(
            "INSERT INTO duel_history (challenger_id, opponent_id, winner_id, bet_amount) VALUES ($1, $2, $3, $4)",
            ctx.author.id, member.id, winner.id, amount,
        )

        wins_count = await db.fetchval("SELECT duel_wins FROM users WHERE user_id = $1", winner.id)
        if wins_count >= 10:
            await check_achievement(winner.id, "duel_wins_10")

        if amount > 0:
            payout = amount * 2
            await add_coins(winner.id, payout)
            await ctx.send(f"{winner.mention} wins and gets **{payout:,}** coins")
        else:
            await ctx.send(f"{winner.mention} wins the duel")

    @commands.command(name="fight")
    async def fight_cmd(self, ctx, member: discord.Member):
        """fight someone for fun, no coins involved"""
        if member.id == ctx.author.id:
            await ctx.send("fighting yourself is a philosophical exercise not a discord command")
            return

        moves = [
            "{attacker} lunges forward with a devastating combo and {defender} stumbles",
            "{attacker} throws a wild haymaker and {defender} barely ducks",
            "{attacker} executes a perfect spinning kick and {defender} is not handling it well",
            "{attacker} trash talks mid-fight and {defender} is distracted, paying for it",
            "{attacker} pulls out a tactical banana peel and {defender} slips",
        ]
        finale_win = [
            "{winner} finishes it with a legendary move and {loser} is on the floor",
            "{winner} achieves total victory and {loser} needs a moment to recover",
            "{winner} wins by a wide margin and {loser} is technically still in the server",
        ]
        if random.random() < 0.5:
            winner, loser = ctx.author, member
        else:
            winner, loser = member, ctx.author

        play_by_play = random.sample(moves, k=3)
        for move in play_by_play:
            attacker = random.choice([ctx.author, member])
            defender = member if attacker == ctx.author else ctx.author
            await ctx.send(move.format(attacker=attacker.display_name, defender=defender.display_name))
            await asyncio.sleep(1.2)

        finale = random.choice(finale_win)
        await ctx.send(finale.format(winner=winner.mention, loser=loser.display_name))


async def setup(bot):
    await bot.add_cog(Games(bot))
