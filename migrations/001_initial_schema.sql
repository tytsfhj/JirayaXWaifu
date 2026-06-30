-- Migration 001: Initial schema for Jiraya X Waifu Bot

-- Schema migrations tracking
CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ DEFAULT NOW()
);

-- Users
CREATE TABLE IF NOT EXISTS users (
    user_id BIGINT PRIMARY KEY,
    username TEXT DEFAULT '',
    first_name TEXT DEFAULT '',
    last_name TEXT DEFAULT '',
    coins BIGINT DEFAULT 0,
    is_premium BOOLEAN DEFAULT FALSE,
    is_banned BOOLEAN DEFAULT FALSE,
    rank TEXT DEFAULT 'Genin',
    language TEXT DEFAULT 'en',
    prestige_level INTEGER DEFAULT 0,
    opted_out_reminders BOOLEAN DEFAULT FALSE,
    last_seen TIMESTAMPTZ DEFAULT NOW(),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
CREATE INDEX IF NOT EXISTS idx_users_coins ON users(coins DESC);

-- Sudo users
CREATE TABLE IF NOT EXISTS sudo_users (
    user_id BIGINT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    granted_at TIMESTAMPTZ DEFAULT NOW()
);

-- Groups/Chats
CREATE TABLE IF NOT EXISTS groups (
    chat_id BIGINT PRIMARY KEY,
    title TEXT DEFAULT '',
    is_active BOOLEAN DEFAULT TRUE,
    jiraya_enabled BOOLEAN DEFAULT TRUE,
    jiraya_mode TEXT DEFAULT 'normal',
    joined_at TIMESTAMPTZ DEFAULT NOW()
);

-- Characters
CREATE TABLE IF NOT EXISTS characters (
    id BIGSERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    series TEXT DEFAULT 'Unknown',
    rarity TEXT NOT NULL CHECK (rarity IN ('Common','Uncommon','Rare','Epic','Legendary','Mythic')),
    lore TEXT DEFAULT '',
    image_url TEXT DEFAULT '',
    gender TEXT DEFAULT 'waifu',
    source TEXT DEFAULT 'manual',
    is_active BOOLEAN DEFAULT TRUE,
    is_event BOOLEAN DEFAULT FALSE,
    event_start TIMESTAMPTZ,
    event_end TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_characters_rarity ON characters(rarity);
CREATE INDEX IF NOT EXISTS idx_characters_active ON characters(is_active);

-- User character collections
CREATE TABLE IF NOT EXISTS user_characters (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    character_id BIGINT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    level INTEGER DEFAULT 1,
    affection INTEGER DEFAULT 0,
    in_auction BOOLEAN DEFAULT FALSE,
    obtained_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(user_id, character_id)
);

CREATE INDEX IF NOT EXISTS idx_user_characters_user ON user_characters(user_id);
CREATE INDEX IF NOT EXISTS idx_user_characters_char ON user_characters(character_id);

-- Premium memberships
CREATE TABLE IF NOT EXISTS premium_memberships (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    is_active BOOLEAN DEFAULT TRUE,
    granted_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ,
    UNIQUE(user_id)
);

-- Economy transactions
CREATE TABLE IF NOT EXISTS transactions (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    amount INTEGER NOT NULL,
    reason TEXT DEFAULT '',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_transactions_user ON transactions(user_id);

-- Daily rewards / streaks
CREATE TABLE IF NOT EXISTS daily_rewards (
    user_id BIGINT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    last_claimed TIMESTAMPTZ NOT NULL,
    streak INTEGER DEFAULT 1
);

-- Shop items
CREATE TABLE IF NOT EXISTS shop_items (
    id BIGSERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    price INTEGER NOT NULL,
    item_type TEXT NOT NULL,
    value TEXT DEFAULT '1',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- User owned items
CREATE TABLE IF NOT EXISTS user_items (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    item_type TEXT NOT NULL,
    item_name TEXT DEFAULT '',
    quantity INTEGER DEFAULT 1,
    UNIQUE(user_id, item_type)
);

CREATE INDEX IF NOT EXISTS idx_user_items_user ON user_items(user_id);

-- Gacha pity tracking
CREATE TABLE IF NOT EXISTS gacha_pity (
    user_id BIGINT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    pulls_since_legendary INTEGER DEFAULT 0
);

-- Wishlists
CREATE TABLE IF NOT EXISTS wishlists (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    character_id BIGINT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    added_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(user_id, character_id)
);

-- Bounties
CREATE TABLE IF NOT EXISTS bounties (
    id BIGSERIAL PRIMARY KEY,
    bounty_type TEXT NOT NULL CHECK (bounty_type IN ('daily','weekly','monthly','manual')),
    target_char_id BIGINT REFERENCES characters(id) ON DELETE SET NULL,
    target_rarity TEXT,
    prize_coins INTEGER NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    claimed_by BIGINT REFERENCES users(user_id) ON DELETE SET NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_bounties_active ON bounties(is_active);

-- Daily quests
CREATE TABLE IF NOT EXISTS quests (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    quest_key TEXT NOT NULL,
    description TEXT NOT NULL,
    target INTEGER NOT NULL,
    progress INTEGER DEFAULT 0,
    reward INTEGER NOT NULL,
    completed BOOLEAN DEFAULT FALSE,
    quest_date DATE NOT NULL,
    UNIQUE(user_id, quest_key, quest_date)
);

CREATE INDEX IF NOT EXISTS idx_quests_user_date ON quests(user_id, quest_date);

-- Trades
CREATE TABLE IF NOT EXISTS trades (
    id BIGSERIAL PRIMARY KEY,
    offerer_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    target_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    offerer_char_id BIGINT REFERENCES characters(id) ON DELETE SET NULL,
    target_char_id BIGINT REFERENCES characters(id) ON DELETE SET NULL,
    completed_at TIMESTAMPTZ DEFAULT NOW()
);

-- Duels stats
CREATE TABLE IF NOT EXISTS duel_stats (
    user_id BIGINT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    total_duels INTEGER DEFAULT 0,
    wins INTEGER DEFAULT 0
);

-- Auctions
CREATE TABLE IF NOT EXISTS auctions (
    id BIGSERIAL PRIMARY KEY,
    seller_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    character_id BIGINT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    start_bid INTEGER NOT NULL,
    current_bid INTEGER NOT NULL,
    highest_bidder_id BIGINT REFERENCES users(user_id) ON DELETE SET NULL,
    is_active BOOLEAN DEFAULT TRUE,
    ends_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_auctions_active ON auctions(is_active);
CREATE INDEX IF NOT EXISTS idx_auctions_ends ON auctions(ends_at);

-- Referrals
CREATE TABLE IF NOT EXISTS referrals (
    id BIGSERIAL PRIMARY KEY,
    referrer_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    referred_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(referred_id)
);

-- Achievements
CREATE TABLE IF NOT EXISTS user_achievements (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    achievement_key TEXT NOT NULL,
    earned_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_achievements_user ON user_achievements(user_id);

-- Group stats (for tournament/leaderboard)
CREATE TABLE IF NOT EXISTS group_stats (
    id BIGSERIAL PRIMARY KEY,
    chat_id BIGINT NOT NULL REFERENCES groups(chat_id) ON DELETE CASCADE,
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    guess_count INTEGER DEFAULT 0,
    week_start TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(chat_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_group_stats_chat ON group_stats(chat_id);

-- Feedback
CREATE TABLE IF NOT EXISTS feedback (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    username TEXT DEFAULT '',
    message TEXT NOT NULL,
    submitted_at TIMESTAMPTZ DEFAULT NOW()
);

-- Character reports
CREATE TABLE IF NOT EXISTS character_reports (
    id BIGSERIAL PRIMARY KEY,
    reporter_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    character_id BIGINT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    reason TEXT NOT NULL,
    reviewed BOOLEAN DEFAULT FALSE,
    reported_at TIMESTAMPTZ DEFAULT NOW()
);

-- Changelog
CREATE TABLE IF NOT EXISTS changelog (
    id BIGSERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Seed a welcome changelog entry
INSERT INTO changelog (title, description) 
VALUES ('🚀 Bot Launched!', 'Jiraya X Waifu is now live! Catch waifus, duel friends, and chat with the legendary Sannin.')
ON CONFLICT DO NOTHING;
