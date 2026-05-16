import logging
import random
from datetime import datetime, timezone

import discord
from discord.ext import commands

import config
from utils.embeds import send_response, build_embed
from utils.economy import ensure_user, get_user, add_coins, add_xp, check_achievement
from database import database as db

log = logging.getLogger("elijah.cogs.gambling")

SLOT_SYMBOLS = ["cherry", "lemon", "orange", "plum", "bar", "seven", "seven", "seven"]
SLOT_DISPLAY = {
    "cherry": "Ch",
    "lemon": "Le",
    "orange": "Or",
    "plum": "Pl",
    "bar": "Ba",
    "seven": "7",
}


async def validate_bet(ctx, amount: int) -> bool:
    if amount < config.MIN_BET:
        await ctx.send(f"minimum bet is **{config.MIN_BET:,}** coins")
        return False
    if amount > config.MAX_BET:
        await ctx.send(f"maximum bet is **{config.MAX_BET:,}** coins")
        return False
    row = await get_user(ctx.author.id)
    if not row or row["balance"] < amount:
        bal = row["balance"] if row else 0
        await ctx.send(f"you only have **{bal:,}** coins")
        return False
    return True


async def record_gamble(user_id: int, game_type: str, bet: int, result: str, payout: int):
    await db.execute(
        "INSERT INTO gambling_history (user_id, game_type, bet_amount, result, payout) VALUES ($1, $2, $3, $4, $5)",
        user_id, game_type, bet, result, payout,
    )
    if result == "win":
        await db.execute(
            "UPDATE users SET gambling_wins = gambling_wins + 1, gambling_total_won = gambling_total_won + $1, updated_at = NOW() WHERE user_id = $2",
            payout, user_id,
        )
    else:
        await db.execute(
            "UPDATE users SET gambling_losses = gambling_losses + 1, gambling_total_lost = gambling_total_lost + $1, updated_at = NOW() WHERE user_id = $2",
            bet, user_id,
        )
    wins = await db.fetchval("SELECT gambling_wins FROM users WHERE user_id = $1", user_id)
    if wins == 1:
        await check_achievement(user_id, "first_gamble")


def get_luck_boost(row) -> float:
    return float(row["gamble_luck_boost"] or 1.0)


class BlackjackView(discord.ui.View):
    def __init__(self, ctx, bet: int, deck: list, player_hand: list, dealer_hand: list):
        super().__init__(timeout=60)
        self.ctx = ctx
        self.bet = bet
        self.deck = deck
        self.player_hand = player_hand
        self.dealer_hand = dealer_hand
        self.finished = False

    def hand_value(self, hand: list) -> int:
        val = sum(min(c, 10) for c in hand)
        aces = hand.count(11)
        while val > 21 and aces:
            val -= 10
            aces -= 1
        return val

    def hand_str(self, hand: list, hide_second: bool = False) -> str:
        symbols = {11: "A", 12: "J", 13: "Q", 14: "K"}
        cards = []
        for i, c in enumerate(hand):
            if i == 1 and hide_second:
                cards.append("??")
            else:
                label = symbols.get(c, str(c))
                cards.append(f"[{label}]")
        return " ".join(cards)

    def draw(self) -> int:
        return self.deck.pop()

    async def end_game(self, interaction: discord.Interaction):
        self.finished = True
        for item in self.children:
            item.disabled = True

        while self.hand_value(self.dealer_hand) < 17:
            self.dealer_hand.append(self.draw())

        pv = self.hand_value(self.player_hand)
        dv = self.hand_value(self.dealer_hand)

        if pv > 21:
            result, net = "loss", -self.bet
            msg = f"busted at **{pv}**, dealer had **{dv}**, money's gone"
        elif dv > 21 or pv > dv:
            result, net = "win", self.bet
            msg = f"you win, **{pv}** beats dealer's **{dv}**, +{self.bet:,} coins"
        elif pv == dv:
            result, net = "tie", 0
            msg = f"push, both at **{pv}**, nobody wins nobody loses"
        else:
            result, net = "loss", -self.bet
            msg = f"dealer wins with **{dv}** over your **{pv}**, -{self.bet:,} coins"

        await add_coins(self.ctx.author.id, net)
        await record_gamble(self.ctx.author.id, "blackjack", self.bet, result, self.bet if result == "win" else 0)

        embed = build_embed(
            title="blackjack",
            description=msg,
            fields=[
                ("your hand", f"{self.hand_str(self.player_hand)} = {pv}", True),
                ("dealer hand", f"{self.hand_str(self.dealer_hand)} = {dv}", True),
            ],
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Hit", style=discord.ButtonStyle.green)
    async def hit_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.ctx.author.id:
            await interaction.response.send_message("not your game", ephemeral=True)
            return
        self.player_hand.append(self.draw())
        pv = self.hand_value(self.player_hand)
        if pv >= 21:
            await self.end_game(interaction)
            return
        embed = build_embed(
            title="blackjack",
            fields=[
                ("your hand", f"{self.hand_str(self.player_hand)} = {pv}", True),
                ("dealer hand", f"{self.hand_str(self.dealer_hand, hide_second=True)} = ?", True),
            ],
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Stand", style=discord.ButtonStyle.red)
    async def stand_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.ctx.author.id:
            await interaction.response.send_message("not your game", ephemeral=True)
            return
        await self.end_game(interaction)

    async def on_timeout(self):
        if not self.finished:
            await add_coins(self.ctx.author.id, -self.bet)
            await record_gamble(self.ctx.author.id, "blackjack", self.bet, "loss", 0)
            try:
                await self.ctx.send("blackjack timed out, dealer wins by default")
            except Exception:
                pass


class Gambling(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="coinflip", aliases=["cf"])
    async def coinflip_cmd(self, ctx, amount: int):
        """flip a coin, win double or lose it all"""
        await ensure_user(ctx.author.id, str(ctx.author))
        if not await validate_bet(ctx, amount):
            return
        await add_coins(ctx.author.id, -amount)

        row = await get_user(ctx.author.id)
        luck = get_luck_boost(row)
        win = random.random() < (0.5 * luck)
        payout = int(amount * config.COINFLIP_MULTIPLIER) if win else 0

        if win:
            await add_coins(ctx.author.id, payout)
            await record_gamble(ctx.author.id, "coinflip", amount, "win", payout)
            result_text = f"heads, you win **{payout:,}** coins"
        else:
            await record_gamble(ctx.author.id, "coinflip", amount, "loss", 0)
            result_text = f"tails, you lose **{amount:,}** coins"

        await send_response(ctx, title="coinflip", description=result_text, plain_text=result_text)

    @commands.command(name="slots")
    async def slots_cmd(self, ctx, amount: int):
        """spin the slots, three matching symbols means glory"""
        await ensure_user(ctx.author.id, str(ctx.author))
        if not await validate_bet(ctx, amount):
            return
        await add_coins(ctx.author.id, -amount)

        row = await get_user(ctx.author.id)
        luck = get_luck_boost(row)

        reel1 = random.choices(SLOT_SYMBOLS, k=1)[0]
        reel2 = random.choices(SLOT_SYMBOLS, k=1)[0]
        reel3 = random.choices(SLOT_SYMBOLS, k=1)[0]

        display = f"[ {SLOT_DISPLAY[reel1]} | {SLOT_DISPLAY[reel2]} | {SLOT_DISPLAY[reel3]} ]"

        if reel1 == reel2 == reel3 == "seven":
            multiplier = 10.0 * luck
            payout = int(amount * multiplier)
            msg = f"JACKPOT **{display}** you win **{payout:,}** coins"
            result = "win"
        elif reel1 == reel2 == reel3:
            multiplier = 5.0 * luck
            payout = int(amount * multiplier)
            msg = f"three of a kind **{display}** you win **{payout:,}** coins"
            result = "win"
        elif reel1 == reel2 or reel2 == reel3 or reel1 == reel3:
            multiplier = 1.5 * luck
            payout = int(amount * multiplier)
            msg = f"pair **{display}** you win **{payout:,}** coins"
            result = "win"
        else:
            payout = 0
            msg = f"nothing **{display}** you lose **{amount:,}** coins"
            result = "loss"

        if result == "win":
            await add_coins(ctx.author.id, payout)
        await record_gamble(ctx.author.id, "slots", amount, result, payout)
        await send_response(ctx, title="slot machine", description=msg, plain_text=msg)

    @commands.command(name="blackjack", aliases=["bj"])
    async def blackjack_cmd(self, ctx, amount: int):
        """classic blackjack, beat 21 without going over"""
        await ensure_user(ctx.author.id, str(ctx.author))
        if not await validate_bet(ctx, amount):
            return
        await add_coins(ctx.author.id, -amount)

        if amount >= 10000:
            await check_achievement(ctx.author.id, "bet_10k")

        deck = list(range(2, 15)) * 4
        random.shuffle(deck)
        player = [deck.pop(), deck.pop()]
        dealer = [deck.pop(), deck.pop()]

        view = BlackjackView(ctx, amount, deck, player, dealer)
        pv = view.hand_value(player)

        embed = build_embed(
            title="blackjack",
            description=f"bet: **{amount:,}** coins",
            fields=[
                ("your hand", f"{view.hand_str(player)} = {pv}", True),
                ("dealer hand", f"{view.hand_str(dealer, hide_second=True)} = ?", True),
            ],
        )
        await ctx.send(embed=embed, view=view)

    @commands.command(name="roulette", aliases=["rl"])
    async def roulette_cmd(self, ctx, amount: int, bet_type: str = "red"):
        """spin the roulette wheel, bet red/black or a number 0-36"""
        await ensure_user(ctx.author.id, str(ctx.author))
        if not await validate_bet(ctx, amount):
            return

        valid_colors = ("red", "black", "green")
        is_number = bet_type.isdigit() and 0 <= int(bet_type) <= 36
        if bet_type.lower() not in valid_colors and not is_number:
            await ctx.send("bet type must be `red`, `black`, `green`, or a number 0-36")
            return

        await add_coins(ctx.author.id, -amount)
        row = await get_user(ctx.author.id)
        luck = get_luck_boost(row)

        result_num = random.randint(0, 36)
        red_nums = {1,3,5,7,9,12,14,16,18,19,21,23,25,27,30,32,34,36}
        result_color = "green" if result_num == 0 else ("red" if result_num in red_nums else "black")

        payout = 0
        won = False
        if is_number and int(bet_type) == result_num:
            payout = int(amount * 36 * luck)
            won = True
        elif not is_number and bet_type.lower() == result_color:
            if result_color == "green":
                payout = int(amount * 18 * luck)
            else:
                payout = int(amount * 2 * luck)
            won = True

        result = "win" if won else "loss"
        if won:
            await add_coins(ctx.author.id, payout)
            msg = f"ball lands on **{result_num} {result_color}**, you bet `{bet_type}` and win **{payout:,}** coins"
        else:
            msg = f"ball lands on **{result_num} {result_color}**, you bet `{bet_type}` and lose **{amount:,}** coins"

        await record_gamble(ctx.author.id, "roulette", amount, result, payout)
        await send_response(ctx, title="roulette", description=msg, plain_text=msg)

    @commands.command(name="highlow", aliases=["hl"])
    async def highlow_cmd(self, ctx, amount: int):
        """guess if the next card is higher or lower"""
        await ensure_user(ctx.author.id, str(ctx.author))
        if not await validate_bet(ctx, amount):
            return

        current = random.randint(1, 13)
        symbols = {1: "A", 11: "J", 12: "Q", 13: "K"}
        label = symbols.get(current, str(current))

        await ctx.send(f"current card: **[{label}]**, type `high` or `low` within 15 seconds")

        def check(m):
            return m.author.id == ctx.author.id and m.channel.id == ctx.channel.id and m.content.lower() in ("high", "low")

        try:
            msg = await self.bot.wait_for("message", timeout=15.0, check=check)
        except Exception:
            await ctx.send("too slow")
            return

        guess = msg.content.lower()
        next_card = random.randint(1, 13)
        next_label = symbols.get(next_card, str(next_card))

        await add_coins(ctx.author.id, -amount)
        row = await get_user(ctx.author.id)
        luck = get_luck_boost(row)

        won = (guess == "high" and next_card > current) or (guess == "low" and next_card < current)
        if next_card == current:
            won = False

        if won:
            payout = int(amount * 2 * luck)
            await add_coins(ctx.author.id, payout)
            await record_gamble(ctx.author.id, "highlow", amount, "win", payout)
            result_text = f"next card: **[{next_label}]**, correct, you win **{payout:,}** coins"
        else:
            await record_gamble(ctx.author.id, "highlow", amount, "loss", 0)
            result_text = f"next card: **[{next_label}]**, wrong, you lose **{amount:,}** coins"

        await send_response(ctx, title="high/low", description=result_text, plain_text=result_text)

    @commands.command(name="dice")
    async def dice_cmd(self, ctx, amount: int, guess: int = None):
        """roll a six-sided die, guess exact number for 6x, or 2x for rolling 4+"""
        await ensure_user(ctx.author.id, str(ctx.author))
        if not await validate_bet(ctx, amount):
            return
        if guess is not None and not (1 <= guess <= 6):
            await ctx.send("guess must be 1 through 6")
            return

        await add_coins(ctx.author.id, -amount)
        row = await get_user(ctx.author.id)
        luck = get_luck_boost(row)
        result = random.randint(1, 6)

        if guess is not None:
            if result == guess:
                payout = int(amount * 6 * luck)
                await add_coins(ctx.author.id, payout)
                await record_gamble(ctx.author.id, "dice", amount, "win", payout)
                msg = f"rolled **{result}**, exact match, you win **{payout:,}** coins"
            else:
                await record_gamble(ctx.author.id, "dice", amount, "loss", 0)
                msg = f"rolled **{result}**, you guessed {guess}, nope, -{amount:,} coins"
        else:
            payout = int(amount * 2 * luck) if result >= 4 else 0
            if payout:
                await add_coins(ctx.author.id, payout)
                await record_gamble(ctx.author.id, "dice", amount, "win", payout)
                msg = f"rolled **{result}**, high roll, +**{payout:,}** coins"
            else:
                await record_gamble(ctx.author.id, "dice", amount, "loss", 0)
                msg = f"rolled **{result}**, low roll, -{amount:,} coins"

        await send_response(ctx, title="dice", description=msg, plain_text=msg)

    @commands.command(name="bet")
    async def bet_cmd(self, ctx, amount: int, target: discord.Member = None):
        """head-to-head dice bet against another user"""
        if target is None:
            await ctx.send("mention someone to bet against")
            return
        if target.id == ctx.author.id:
            await ctx.send("can't bet against yourself")
            return
        if target.bot:
            await ctx.send("bots don't gamble")
            return

        await ensure_user(ctx.author.id, str(ctx.author))
        await ensure_user(target.id, str(target))

        if not await validate_bet(ctx, amount):
            return

        target_row = await get_user(target.id)
        if target_row["balance"] < amount:
            await ctx.send(f"{target.display_name} can't cover that bet")
            return

        await ctx.send(f"{target.mention}, {ctx.author.display_name} challenges you to a **{amount:,}** coin dice bet, type `accept` within 30s")

        def check(m):
            return m.author.id == target.id and m.channel.id == ctx.channel.id and m.content.lower() == "accept"

        try:
            await self.bot.wait_for("message", timeout=30.0, check=check)
        except Exception:
            await ctx.send("challenge timed out, no coins lost")
            return

        await add_coins(ctx.author.id, -amount)
        await add_coins(target.id, -amount)

        roll1 = random.randint(1, 6)
        roll2 = random.randint(1, 6)

        if roll1 > roll2:
            winner, loser = ctx.author, target
        elif roll2 > roll1:
            winner, loser = target, ctx.author
        else:
            await add_coins(ctx.author.id, amount)
            await add_coins(target.id, amount)
            await ctx.send(f"both rolled **{roll1}**, tie, coins returned")
            return

        payout = amount * 2
        await add_coins(winner.id, payout)
        await record_gamble(winner.id, "bet", amount, "win", payout)
        await record_gamble(loser.id, "bet", amount, "loss", 0)

        await ctx.send(f"{ctx.author.display_name} rolled **{roll1}**, {target.display_name} rolled **{roll2}**, {winner.mention} wins **{payout:,}** coins")


async def setup(bot):
    await bot.add_cog(Gambling(bot))
