import logging
from database.database import get_pool

log = logging.getLogger("elijah.migrations")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    user_id BIGINT PRIMARY KEY,
    username VARCHAR(100),
    balance BIGINT NOT NULL DEFAULT 0,
    xp BIGINT NOT NULL DEFAULT 0,
    total_messages INTEGER NOT NULL DEFAULT 0,
    voice_minutes INTEGER NOT NULL DEFAULT 0,
    daily_streak INTEGER NOT NULL DEFAULT 0,
    last_daily TIMESTAMPTZ,
    last_hourly TIMESTAMPTZ,
    last_message_reward TIMESTAMPTZ,
    last_rep_given TIMESTAMPTZ,
    reputation INTEGER NOT NULL DEFAULT 0,
    gambling_wins INTEGER NOT NULL DEFAULT 0,
    gambling_losses INTEGER NOT NULL DEFAULT 0,
    gambling_total_won BIGINT NOT NULL DEFAULT 0,
    gambling_total_lost BIGINT NOT NULL DEFAULT 0,
    duel_wins INTEGER NOT NULL DEFAULT 0,
    duel_losses INTEGER NOT NULL DEFAULT 0,
    rob_attempts INTEGER NOT NULL DEFAULT 0,
    rob_successes INTEGER NOT NULL DEFAULT 0,
    passive_income_rate INTEGER NOT NULL DEFAULT 0,
    title VARCHAR(100),
    badge VARCHAR(100),
    background VARCHAR(100),
    gamble_luck_boost NUMERIC NOT NULL DEFAULT 1.0,
    xp_boost NUMERIC NOT NULL DEFAULT 1.0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS user_preferences (
    user_id BIGINT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    response_mode VARCHAR(10) NOT NULL DEFAULT 'embed',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS bot_settings (
    key VARCHAR(100) PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS shop_items (
    item_id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT,
    category VARCHAR(50) NOT NULL,
    price BIGINT NOT NULL,
    duration_hours INTEGER,
    effect_value NUMERIC,
    is_available BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS inventory (
    inventory_id SERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    item_id INTEGER NOT NULL REFERENCES shop_items(item_id) ON DELETE CASCADE,
    quantity INTEGER NOT NULL DEFAULT 1,
    purchased_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ,
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE(user_id, item_id)
);

CREATE TABLE IF NOT EXISTS marriages (
    marriage_id SERIAL PRIMARY KEY,
    user1_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    user2_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    married_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(user1_id, user2_id),
    CHECK(user1_id < user2_id)
);

CREATE TABLE IF NOT EXISTS achievements (
    achievement_id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT NOT NULL,
    reward_coins BIGINT NOT NULL DEFAULT 0,
    reward_xp BIGINT NOT NULL DEFAULT 0,
    trigger_key VARCHAR(100) NOT NULL UNIQUE,
    is_hidden BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS user_achievements (
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    achievement_id INTEGER NOT NULL REFERENCES achievements(achievement_id) ON DELETE CASCADE,
    unlocked_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY(user_id, achievement_id)
);

CREATE TABLE IF NOT EXISTS voice_sessions (
    session_id SERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    channel_id BIGINT NOT NULL,
    join_time TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    leave_time TIMESTAMPTZ,
    minutes_earned INTEGER,
    coins_earned BIGINT
);

CREATE TABLE IF NOT EXISTS cooldowns (
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    command VARCHAR(50) NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY(user_id, command)
);

CREATE TABLE IF NOT EXISTS gambling_history (
    game_id SERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    game_type VARCHAR(50) NOT NULL,
    bet_amount BIGINT NOT NULL,
    result VARCHAR(10) NOT NULL,
    payout BIGINT NOT NULL DEFAULT 0,
    played_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS duel_history (
    duel_id SERIAL PRIMARY KEY,
    challenger_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    opponent_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    winner_id BIGINT REFERENCES users(user_id) ON DELETE SET NULL,
    bet_amount BIGINT NOT NULL DEFAULT 0,
    duel_type VARCHAR(50) NOT NULL DEFAULT 'standard',
    played_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS event_history (
    event_id SERIAL PRIMARY KEY,
    event_type VARCHAR(50) NOT NULL,
    winner_id BIGINT REFERENCES users(user_id) ON DELETE SET NULL,
    reward_coins BIGINT NOT NULL DEFAULT 0,
    participants INTEGER NOT NULL DEFAULT 0,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_users_balance ON users(balance DESC);
CREATE INDEX IF NOT EXISTS idx_users_xp ON users(xp DESC);
CREATE INDEX IF NOT EXISTS idx_users_voice_minutes ON users(voice_minutes DESC);
CREATE INDEX IF NOT EXISTS idx_users_duel_wins ON users(duel_wins DESC);
CREATE INDEX IF NOT EXISTS idx_inventory_user_id ON inventory(user_id);
CREATE INDEX IF NOT EXISTS idx_voice_sessions_user_id ON voice_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_voice_sessions_active ON voice_sessions(user_id) WHERE leave_time IS NULL;
CREATE INDEX IF NOT EXISTS idx_gambling_history_user_id ON gambling_history(user_id);
CREATE INDEX IF NOT EXISTS idx_cooldowns_expires ON cooldowns(expires_at);
CREATE INDEX IF NOT EXISTS idx_user_achievements_user ON user_achievements(user_id);
"""

SEED_ACHIEVEMENTS = [
    ("First Steps", "Send your very first message.", 50, 0, "first_message", False),
    ("Gambler's Debut", "Play your first gambling game.", 100, 0, "first_gamble", False),
    ("Voice Lurker", "Spend 60 minutes in voice channels.", 200, 0, "voice_60", True),
    ("Voice Addict", "Spend 600 minutes in voice channels.", 1000, 0, "voice_600", True),
    ("Chatterbox", "Send 100 messages.", 300, 0, "messages_100", True),
    ("Social Butterfly", "Send 1000 messages.", 1500, 0, "messages_1000", True),
    ("Richie Rich", "Accumulate 100,000 coins.", 5000, 0, "balance_100k", True),
    ("Lucky Streak", "Win 10 gambling games in a row.", 2000, 0, "gamble_streak_10", True),
    ("High Roller", "Bet 10,000 coins in a single game.", 500, 0, "bet_10k", True),
    ("Duel Champion", "Win 10 duels.", 1000, 0, "duel_wins_10", True),
    ("Married Life", "Get married.", 200, 0, "married", False),
    ("Daily Devotee", "Claim daily reward 7 days in a row.", 700, 0, "streak_7", True),
    ("Rob Baron", "Successfully rob someone 5 times.", 500, 0, "rob_5", True),
    ("Reputation King", "Reach 50 reputation points.", 1000, 0, "rep_50", True),
]

SEED_SHOP = [
    ("The Magnificent", "A title that radiates pure self-importance.", "title", 500, None, None),
    ("Chaos Agent", "For those who live to watch the world burn.", "title", 750, None, None),
    ("Coin Hoarder", "A title for the financially obsessed.", "title", 1000, None, None),
    ("Legendary Lurker", "Watched. Waited. Said nothing. Iconic.", "title", 2000, None, None),
    ("Gold Badge", "Shiny. That's it. That's the whole pitch.", "badge", 800, None, None),
    ("Diamond Badge", "You spent coins on a digital badge. No regrets.", "badge", 2000, None, None),
    ("Neon Background", "Profile background: electric neon grid.", "background", 1500, None, None),
    ("Space Background", "Profile background: deep space vibes.", "background", 2000, None, None),
    ("XP Booster", "Double XP for 24 hours. Go nuts.", "boost", 1000, 24, 2.0),
    ("Lucky Charm", "10% better gambling odds for 12 hours.", "boost", 750, 12, 1.1),
    ("Coin Magnet", "Passive income of 5 coins per hour.", "passive", 3000, None, 5),
    ("Gold Mine", "Passive income of 15 coins per hour.", "passive", 8000, None, 15),
    ("Prank Bomb", "Steal 50 coins from a random user next command.", "prank", 200, None, 50),
]


async def run_migrations() -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(SCHEMA_SQL)
        log.info("Schema verified and created.")

        for name, desc, coins, xp, key, hidden in SEED_ACHIEVEMENTS:
            await conn.execute(
                """
                INSERT INTO achievements (name, description, reward_coins, reward_xp, trigger_key, is_hidden)
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (trigger_key) DO NOTHING
                """,
                name, desc, coins, xp, key, hidden,
            )

        for name, desc, cat, price, dur, effect in SEED_SHOP:
            await conn.execute(
                """
                INSERT INTO shop_items (name, description, category, price, duration_hours, effect_value)
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (name) DO NOTHING
                """,
                name, desc, cat, price, dur, effect,
            )

        log.info("Seed data inserted.")
