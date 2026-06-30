"""
Apply the full database schema to Supabase.
Run this ONCE before starting the bot.
Usage: python setup_db.py
"""
import os
import sys
from dotenv import load_dotenv

load_dotenv()

try:
    from supabase import create_client
    import httpx
except ImportError as e:
    print(f"Missing dependency: {e}")
    sys.exit(1)

SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")

if not SUPABASE_URL or not SUPABASE_KEY:
    print("ERROR: SUPABASE_URL and SUPABASE_KEY must be set.")
    sys.exit(1)

# --- Execute SQL via Supabase Management API ---
# The Management API allows raw SQL execution unlike the PostgREST client.

MANAGEMENT_URL = SUPABASE_URL.rstrip("/") + "/rest/v1/rpc/exec_sql"
PROJECT_REF = SUPABASE_URL.rstrip("/").split("//")[-1].split(".")[0]

SCHEMA_SQL = """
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

-- Sudo users
CREATE TABLE IF NOT EXISTS sudo_users (
    user_id BIGINT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    granted_at TIMESTAMPTZ DEFAULT NOW()
);

-- Groups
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

-- User collections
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

-- Premium memberships
CREATE TABLE IF NOT EXISTS premium_memberships (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    is_active BOOLEAN DEFAULT TRUE,
    granted_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ,
    UNIQUE(user_id)
);

-- Transactions
CREATE TABLE IF NOT EXISTS transactions (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    amount INTEGER NOT NULL,
    reason TEXT DEFAULT '',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Daily rewards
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

-- User items
CREATE TABLE IF NOT EXISTS user_items (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    item_type TEXT NOT NULL,
    item_name TEXT DEFAULT '',
    quantity INTEGER DEFAULT 1,
    UNIQUE(user_id, item_type)
);

-- Gacha pity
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

-- Quests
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

-- Trades
CREATE TABLE IF NOT EXISTS trades (
    id BIGSERIAL PRIMARY KEY,
    offerer_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    target_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    offerer_char_id BIGINT REFERENCES characters(id) ON DELETE SET NULL,
    target_char_id BIGINT REFERENCES characters(id) ON DELETE SET NULL,
    completed_at TIMESTAMPTZ DEFAULT NOW()
);

-- Duel stats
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

-- Group stats
CREATE TABLE IF NOT EXISTS group_stats (
    id BIGSERIAL PRIMARY KEY,
    chat_id BIGINT NOT NULL REFERENCES groups(chat_id) ON DELETE CASCADE,
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    guess_count INTEGER DEFAULT 0,
    week_start TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(chat_id, user_id)
);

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

-- Seed changelog
INSERT INTO changelog (title, description)
VALUES ('Bot Launched!', 'Jiraya X Waifu is now live!')
ON CONFLICT DO NOTHING;
"""

def apply_schema_via_api():
    """Apply schema using Supabase Management/Admin API."""
    headers = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
    }

    # Parse project ref from URL
    # URL format: https://<ref>.supabase.co
    parts = SUPABASE_URL.rstrip("/").split(".")
    if len(parts) >= 2:
        ref = parts[0].split("//")[-1]
    else:
        print("Could not parse project ref from SUPABASE_URL")
        return False

    # Try Supabase Management API v1 (requires service_role key or PAT)
    mgmt_url = f"https://api.supabase.com/v1/projects/{ref}/database/query"
    try:
        with httpx.Client(timeout=30) as client:
            resp = client.post(
                mgmt_url,
                headers=headers,
                json={"query": SCHEMA_SQL},
            )
            if resp.status_code in (200, 201):
                print("✅ Schema applied via Management API!")
                return True
            else:
                print(f"Management API returned {resp.status_code}: {resp.text[:200]}")
    except Exception as e:
        print(f"Management API failed: {e}")

    return False


def apply_schema_via_rpc():
    """Try applying schema using exec_sql RPC if it exists."""
    db = create_client(SUPABASE_URL, SUPABASE_KEY)
    
    # Split into individual statements
    statements = []
    current = []
    for line in SCHEMA_SQL.split('\n'):
        stripped = line.strip()
        if stripped.startswith('--') or not stripped:
            if current:
                current.append(line)
            continue
        current.append(line)
        if stripped.endswith(';'):
            stmt = '\n'.join(current).strip()
            if stmt:
                statements.append(stmt)
            current = []

    print(f"Applying {len(statements)} SQL statements via RPC...")
    ok = 0
    skip = 0
    fail = 0
    for i, stmt in enumerate(statements):
        try:
            db.rpc("exec_sql", {"sql": stmt}).execute()
            ok += 1
        except Exception as e:
            err = str(e)
            if "already exists" in err or "PGRST202" in err:
                skip += 1
            else:
                print(f"  [{i+1}] Failed: {err[:120]}")
                fail += 1
    
    print(f"Done: {ok} applied, {skip} skipped (already exist), {fail} failed")
    return fail == 0


def verify_tables():
    db = create_client(SUPABASE_URL, SUPABASE_KEY)
    required = [
        "users", "characters", "user_characters", "shop_items",
        "daily_rewards", "gacha_pity", "bounties", "quests",
        "duel_stats", "auctions", "wishlists", "transactions",
        "premium_memberships", "user_achievements", "referrals",
        "trades", "groups", "group_stats", "feedback",
        "character_reports", "changelog", "user_items", "sudo_users",
    ]
    print("\nVerifying tables:")
    missing = []
    for table in required:
        try:
            db.table(table).select("*").limit(0).execute()
            print(f"  ✅ {table}")
        except Exception:
            print(f"  ❌ {table} — MISSING")
            missing.append(table)
    return missing


if __name__ == "__main__":
    print("=" * 55)
    print("  Jiraya X Waifu — Database Setup Script")
    print("=" * 55)
    print(f"\nConnecting to: {SUPABASE_URL[:40]}...")
    print()

    # First try Management API
    print("Step 1: Trying Supabase Management API...")
    success = apply_schema_via_api()

    if not success:
        print("\nStep 2: Trying exec_sql RPC...")
        apply_schema_via_rpc()

    print()
    missing = verify_tables()

    if missing:
        print(f"\n⚠️  {len(missing)} tables still missing.")
        print("\nTo apply the schema manually:")
        print("1. Open https://supabase.com/dashboard/project/_/sql")
        print("2. Copy the contents of migrations/001_initial_schema.sql")
        print("3. Paste into the SQL editor and click Run")
        print("\nAfter applying the schema, run: python seed.py")
        sys.exit(1)
    else:
        print("\n✅ All tables exist!")
        print("\nRunning seed script...")
        try:
            import seed
            seed.seed_owner()
            seed.seed_characters()
            seed.seed_shop()
            print("\n✅ Database setup complete! You can now run: python run.py")
        except Exception as e:
            print(f"\n⚠️  Seed failed: {e}")
            print("Run manually: python seed.py")
