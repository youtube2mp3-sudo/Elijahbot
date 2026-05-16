import logging
import random

import discord
from discord.ext import commands

from utils.embeds import send_response

log = logging.getLogger("elijah.cogs.fun")

FORTUNES = [
    "today's gonna be rough financially but your hair looks great so",
    "a stranger's about to reach out and yeah they def want something",
    "success is around the corner, so is another failure, pick one",
    "you'll make a decision today and it's probably gonna be wrong, it's fine",
    "the stars say your coinflip luck is crazy rn. also the stars lie constantly",
    "something unexpected is happening today, that's what unexpected means, you're welcome",
    "great day to gamble honestly (elijah is not responsible for any losses)",
    "someone's thinking about you right now, probably about money you owe them",
    "your next idea's incoming but the execution is gonna be a bit rough",
    "lucky numbers: 4, 7, 12. unlucky number: whatever you just bet",
]

ROASTS = [
    "you got the energy of a wet cardboard box on a tuesday",
    "i've seen better comebacks from a dictionary",
    "your confidence is inspiring, like genuinely misplaced but inspiring",
    "you're basically a broken vending machine but with better hair",
    "your decisions have philosophers questioning free will fr",
    "you sent that and thought 'yeah this represents me well' bold",
    "solid 6/10 on a scale that goes to 20",
    "you existing is a statistical miracle, maybe use it better",
    "you're not the dumbest person i've met, but don't get comfortable",
    "if effort was coins you'd still be broke loll",
]

COMPLIMENTS = [
    "you're genuinely doing better than you think and that's saying something",
    "your presence in this server is measurably positive, elijah checked",
    "excellent taste in bots, that's just a fact",
    "statistically you're probably in the top half of people and that counts",
    "you're exactly the kind of person this server needs more of",
    "if charisma was currency you'd have a decent balance",
    "you consistently make this server better or at least more interesting",
    "your timing is actually pretty good, not always but enough",
    "the effort you put in doesn't go unnoticed, elijah sees everything",
    "you're doing great, no catch, just a fact",
]

FACTS = [
    "honey never spoils, 3000 year old honey from egyptian tombs is still edible",
    "a group of flamingos is called a flamboyance, as it should be",
    "cleopatra lived closer in time to the moon landing than to the pyramids being built",
    "otters hold hands while sleeping so they don't drift apart",
    "the inventor of the frisbee was turned into a frisbee after death, his request",
    "bananas are berries and strawberries aren't, the world is a lie",
    "a day on venus is longer than a year on venus",
    "there are more possible chess games than atoms in the observable universe",
    "sharks are older than trees by about 50 million years",
    "the average person walks about 100,000 miles in their lifetime, mostly to the kitchen",
]

JOKES = [
    ("why do programmers prefer dark mode?", "because light attracts bugs"),
    ("why did the scarecrow win an award?", "because he was outstanding in his field"),
    ("i told my wife she was drawing her eyebrows too high", "she looked surprised"),
    ("why do cows wear bells?", "because their horns don't work"),
    ("why can't a bike stand on its own?", "it's two-tired"),
    ("what do you call fake spaghetti?", "an impasta"),
    ("why did the math book look so sad?", "it had too many problems"),
    ("what do you call a fish without eyes?", "fsh"),
    ("how does a scientist freshen their breath?", "with experi-mints"),
    ("why can't skeletons fight each other?", "they don't have the guts"),
]

QUOTES = [
    "the only way to do great work is to love what you do -- steve jobs (probably)",
    "if you're going through chaos, keep going -- elijah, 2024",
    "not all those who wander are lost, some are just bad at maps",
    "do not count the days, make the days count, then count them for the stats",
    "the journey of a thousand miles begins with a single step, usually off a curb",
    "in the middle of every difficulty lies opportunity, and also frustration",
    "you miss 100% of the shots you don't take, you also miss some you do take",
    "be the change you want to see in the server",
    "whatever you are, be a good one, or at least a memorable one",
    "luck is when preparation meets opportunity and neither shows up on time",
]


class Fun(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="8ball", aliases=["eightball"])
    async def eightball_cmd(self, ctx, *, question: str):
        """ask the magic 8-ball anything"""
        responses = [
            "it is certain", "without a doubt", "absolutely", "signs point to yes",
            "yes", "most likely", "outlook good", "reply hazy try again",
            "ask again later", "cannot predict now", "concentrate and ask again",
            "do not count on it", "my reply is no", "very doubtful", "outlook not so good",
        ]
        answer = random.choice(responses)
        await send_response(
            ctx,
            title="magic 8-ball",
            description=f"**Q:** {question}\n**A:** {answer}",
            plain_text=f"8-ball: {answer}",
        )

    @commands.command(name="roast")
    async def roast_cmd(self, ctx, member: discord.Member = None):
        """roast someone or yourself"""
        target = member or ctx.author
        roast = random.choice(ROASTS)
        await ctx.send(f"{target.mention} {roast}")

    @commands.command(name="compliment")
    async def compliment_cmd(self, ctx, member: discord.Member = None):
        """give someone a genuine compliment"""
        target = member or ctx.author
        compliment = random.choice(COMPLIMENTS)
        await ctx.send(f"{target.mention} {compliment}")

    @commands.command(name="fact")
    async def fact_cmd(self, ctx):
        """learn something you probably didn't know"""
        f = random.choice(FACTS)
        await send_response(ctx, title="random fact", description=f, plain_text=f)

    @commands.command(name="joke")
    async def joke_cmd(self, ctx):
        """a joke, quality not guaranteed"""
        setup, punchline = random.choice(JOKES)
        await ctx.send(f"{setup}\n> {punchline}")

    @commands.command(name="choose")
    async def choose_cmd(self, ctx, *options):
        """let elijah decide, e!choose pizza burger tacos"""
        if len(options) < 2:
            await ctx.send("give me at least 2 options")
            return
        choice = random.choice(options)
        await ctx.send(f"going with **{choice}**")

    @commands.command(name="ship")
    async def ship_cmd(self, ctx, user1: discord.Member, user2: discord.Member):
        """calculate compatibility between two people"""
        score = random.randint(1, 100)
        if user1.id == user2.id:
            await ctx.send("self-love scores a solid 100")
            return
        bar_len = 20
        filled = int(bar_len * score / 100)
        bar = "#" * filled + "-" * (bar_len - filled)
        comment = (
            "absolutely not" if score < 20 else
            "unlikely" if score < 40 else
            "possible i guess" if score < 60 else
            "actually kinda promising" if score < 80 else
            "basically soulmates"
        )
        await ctx.send(f"{user1.display_name} + {user2.display_name} = **{score}%**\n`[{bar}]`\n{comment}")

    @commands.command(name="rate")
    async def rate_cmd(self, ctx, *, thing: str):
        """elijah rates anything from 0 to 10"""
        score = random.randint(0, 10)
        comment = (
            "terrible honestly" if score < 3 else
            "mediocre at best" if score < 5 else
            "passable" if score < 7 else
            "solid" if score < 9 else
            "exceptional, i rarely say that"
        )
        await ctx.send(f"**{thing}** gets a **{score}/10**, {comment}")

    @commands.command(name="mock")
    async def mock_cmd(self, ctx, *, text: str):
        """convert text to alternating case"""
        mocked = "".join(c.upper() if i % 2 == 0 else c.lower() for i, c in enumerate(text))
        await ctx.send(mocked)

    @commands.command(name="quote")
    async def quote_cmd(self, ctx):
        """a quote, inspirational or otherwise"""
        await ctx.send(random.choice(QUOTES))

    @commands.command(name="fortune")
    async def fortune_cmd(self, ctx):
        """your fortune for today, accuracy sold separately"""
        await ctx.send(random.choice(FORTUNES))

    @commands.command(name="randomuser")
    async def randomuser_cmd(self, ctx):
        """picks a random server member"""
        members = [m for m in ctx.guild.members if not m.bot]
        if not members:
            await ctx.send("no members found somehow")
            return
        chosen = random.choice(members)
        await ctx.send(f"random pick: {chosen.mention}")

    @commands.command(name="pingme")
    async def pingme_cmd(self, ctx):
        """ping yourself"""
        await ctx.send(f"{ctx.author.mention} you asked for this")

    @commands.command(name="rps")
    async def rps_cmd(self, ctx, choice: str):
        """rock paper scissors against elijah"""
        choice = choice.lower()
        if choice not in ("rock", "paper", "scissors"):
            await ctx.send("rock, paper, or scissors, those are the only options")
            return
        elijah_pick = random.choice(["rock", "paper", "scissors"])
        wins = {"rock": "scissors", "paper": "rock", "scissors": "paper"}
        if choice == elijah_pick:
            result = f"tie, both played **{choice}**"
        elif wins[choice] == elijah_pick:
            result = f"you win, you played **{choice}**, elijah played **{elijah_pick}**"
        else:
            result = f"elijah wins, you played **{choice}**, elijah played **{elijah_pick}**"
        await ctx.send(result)

    @commands.command(name="reverse")
    async def reverse_cmd(self, ctx, *, text: str):
        """reverse a string"""
        await ctx.send(text[::-1])

    @commands.command(name="wordcount", aliases=["wc"])
    async def wordcount_cmd(self, ctx, *, text: str):
        """count the words in some text"""
        count = len(text.split())
        await ctx.send(f"**{count}** word(s)")

    @commands.command(name="vibe")
    async def vibe_cmd(self, ctx):
        """check the vibe"""
        vibes = [
            "current vibe: chaotic neutral",
            "vibe check passed, barely",
            "vibe check failed, try again after some wins",
            "vibe is immaculate rn don't ruin it",
            "vibe is questionable, could go either way",
            "maximum chaos energy detected, good thing",
            "vibe is sleepy but persistent, respectable honestly",
        ]
        await ctx.send(random.choice(vibes))

    @commands.command(name="bonk")
    async def bonk_cmd(self, ctx, member: discord.Member):
        """bonk someone"""
        await ctx.send(f"{ctx.author.display_name} bonks {member.display_name}")

    @commands.command(name="flip")
    async def flip_cmd(self, ctx):
        """flip a coin for fun"""
        result = random.choice(["Heads", "Tails"])
        await ctx.send(f"lands on **{result}**")

    @commands.command(name="roll")
    async def roll_cmd(self, ctx, sides: int = 6):
        """roll a die, default is d6"""
        if sides < 2:
            await ctx.send("need at least 2 sides")
            return
        result = random.randint(1, sides)
        await ctx.send(f"rolled a d{sides}: **{result}**")


async def setup(bot):
    await bot.add_cog(Fun(bot))
