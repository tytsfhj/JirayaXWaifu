# Jiraya X Waifu — Database Schema

All tables live in your **Supabase (PostgreSQL)** project.
Apply migrations from `migrations/` on startup, or run them manually in the Supabase SQL editor.

---

## Core Tables

### `users`
Stores every player who has interacted with the bot.

| Column | Type | Description |
|---|---|---|
| `user_id` | BIGINT PK | Telegram user ID |
| `username` | TEXT | Telegram @username |
| `first_name` | TEXT | Display name |
| `last_name` | TEXT | Last name |
| `coins` | BIGINT | Current coin balance |
| `is_premium` | BOOLEAN | Premium status flag |
| `is_banned` | BOOLEAN | Ban flag |
| `rank` | TEXT | Current rank (Genin/Chunin/Jonin/Kage/Hokage) |
| `language` | TEXT | Preferred language (en/hi/hinglish) |
| `prestige_level` | INTEGER | Times prestiged |
| `opted_out_reminders` | BOOLEAN | Inactivity reminder opt-out |
| `last_seen` | TIMESTAMPTZ | Last interaction time |
| `created_at` | TIMESTAMPTZ | Account creation time |

**Indexes:** `username`, `coins DESC`

---

### `characters`
The master character database — waifus and husbandos.

| Column | Type | Description |
|---|---|---|
| `id` | BIGSERIAL PK | Auto-incrementing ID |
| `name` | TEXT | Character name |
| `series` | TEXT | Anime/series name |
| `rarity` | TEXT | One of: Common, Uncommon, Rare, Epic, Legendary, Mythic |
| `lore` | TEXT | Jiraya-style backstory |
| `image_url` | TEXT | Character image URL |
| `gender` | TEXT | waifu or husbando |
| `source` | TEXT | manual / seed / ai_generated |
| `is_active` | BOOLEAN | Whether spawnable |
| `is_event` | BOOLEAN | Event character flag |
| `event_start/end` | TIMESTAMPTZ | Event window |

**Indexes:** `rarity`, `is_active`

---

### `user_characters`
Player collections — which characters each user owns.

| Column | Type | Description |
|---|---|---|
| `id` | BIGSERIAL PK | |
| `user_id` | BIGINT FK → users | Owner |
| `character_id` | BIGINT FK → characters | Which character |
| `level` | INTEGER | Current level (starts at 1) |
| `affection` | INTEGER | Affection score |
| `in_auction` | BOOLEAN | Locked in auction |
| `obtained_at` | TIMESTAMPTZ | When caught |

**Indexes:** `user_id`, `character_id` | **Unique:** `(user_id, character_id)`

---

### `groups`
Telegram groups where the bot is active.

| Column | Type | Description |
|---|---|---|
| `chat_id` | BIGINT PK | Telegram chat ID |
| `title` | TEXT | Group name |
| `is_active` | BOOLEAN | Whether to interact |
| `jiraya_enabled` | BOOLEAN | Chatbot toggle |
| `jiraya_mode` | TEXT | normal/sage/story/pervy |

---

## Economy Tables

### `transactions`
Full audit log of all coin movements.

| Column | Type | Description |
|---|---|---|
| `user_id` | BIGINT FK | Who |
| `amount` | INTEGER | +/- amount |
| `reason` | TEXT | Machine-readable reason code |
| `created_at` | TIMESTAMPTZ | When |

### `daily_rewards`
Streak tracking for daily coin claims.

| Column | Type | Description |
|---|---|---|
| `user_id` | BIGINT PK FK | |
| `last_claimed` | TIMESTAMPTZ | Last /daily time |
| `streak` | INTEGER | Current day streak |

### `shop_items`
Owner-editable shop catalog (data-driven, not hardcoded).

| Column | Type | Description |
|---|---|---|
| `name` | TEXT | Display name |
| `description` | TEXT | What it does |
| `price` | INTEGER | Cost in coins |
| `item_type` | TEXT | Machine-readable type key |
| `value` | TEXT | Effect value (duration, count, etc.) |
| `is_active` | BOOLEAN | Visibility in shop |

### `user_items`
Items owned by players (purchased from shop).

| Column | Type | Description |
|---|---|---|
| `user_id` | BIGINT FK | Owner |
| `item_type` | TEXT | Matches `shop_items.item_type` |
| `quantity` | INTEGER | Count owned |

### `premium_memberships`
Premium status with expiry tracking.

| Column | Type | Description |
|---|---|---|
| `user_id` | BIGINT PK FK | |
| `is_active` | BOOLEAN | Active status |
| `granted_at` | TIMESTAMPTZ | When granted |
| `expires_at` | TIMESTAMPTZ | Expiry (NULL = permanent) |

---

## Gameplay Tables

### `wishlists`
Characters a user wants to catch.

| Column | Type | Description |
|---|---|---|
| `user_id` | BIGINT FK | |
| `character_id` | BIGINT FK | Desired character |
| `added_at` | TIMESTAMPTZ | |

**Unique:** `(user_id, character_id)`

### `bounties`
Active and historical bounty targets.

| Column | Type | Description |
|---|---|---|
| `bounty_type` | TEXT | daily/weekly/monthly/manual |
| `target_char_id` | BIGINT FK | Specific character (nullable = any of rarity) |
| `target_rarity` | TEXT | Rarity target |
| `prize_coins` | INTEGER | Reward |
| `is_active` | BOOLEAN | |
| `claimed_by` | BIGINT FK → users | Who claimed it |
| `expires_at` | TIMESTAMPTZ | |

### `quests`
Daily quests per user per day.

| Column | Type | Description |
|---|---|---|
| `user_id` | BIGINT FK | |
| `quest_key` | TEXT | guess/duel_win/gacha |
| `description` | TEXT | Human-readable goal |
| `target` | INTEGER | Required count |
| `progress` | INTEGER | Current count |
| `reward` | INTEGER | Coins on completion |
| `completed` | BOOLEAN | |
| `quest_date` | DATE | Which day |

**Unique:** `(user_id, quest_key, quest_date)`

### `trades`
Completed character trades.

| Column | Type | Description |
|---|---|---|
| `offerer_id` | BIGINT FK | Proposer |
| `target_id` | BIGINT FK | Other party |
| `offerer_char_id` | BIGINT FK → characters | |
| `target_char_id` | BIGINT FK → characters | |
| `completed_at` | TIMESTAMPTZ | |

### `duel_stats`
Win/loss tracking per user.

| Column | Type | Description |
|---|---|---|
| `user_id` | BIGINT PK FK | |
| `total_duels` | INTEGER | All duels |
| `wins` | INTEGER | Wins only |

### `auctions`
Character auction listings.

| Column | Type | Description |
|---|---|---|
| `seller_id` | BIGINT FK | |
| `character_id` | BIGINT FK | |
| `start_bid` | INTEGER | Starting price |
| `current_bid` | INTEGER | Current highest bid |
| `highest_bidder_id` | BIGINT FK → users | |
| `is_active` | BOOLEAN | |
| `ends_at` | TIMESTAMPTZ | |

### `gacha_pity`
Tracks pulls since last Legendary+ for pity system.

| Column | Type | Description |
|---|---|---|
| `user_id` | BIGINT PK FK | |
| `pulls_since_legendary` | INTEGER | Resets to 0 on Legendary/Mythic pull |

### `referrals`
Referral tracking.

| Column | Type | Description |
|---|---|---|
| `referrer_id` | BIGINT FK | Who shared the link |
| `referred_id` | BIGINT PK FK | New user who joined |
| `created_at` | TIMESTAMPTZ | |

---

## Progression Tables

### `user_achievements`
Earned achievement badges.

| Column | Type | Description |
|---|---|---|
| `user_id` | BIGINT FK | |
| `achievement_key` | TEXT | e.g. first_catch, first_mythic |
| `earned_at` | TIMESTAMPTZ | |

### `group_stats`
Per-user per-group activity for tournaments and leaderboards.

| Column | Type | Description |
|---|---|---|
| `chat_id` | BIGINT FK → groups | |
| `user_id` | BIGINT FK | |
| `guess_count` | INTEGER | Correct guesses |
| `week_start` | TIMESTAMPTZ | Week start for tournament reset |

**Unique:** `(chat_id, user_id)`

---

## Moderation Tables

### `sudo_users`
Users with elevated (sudo) permissions.

| Column | Type | Description |
|---|---|---|
| `user_id` | BIGINT PK FK | |
| `granted_at` | TIMESTAMPTZ | |

### `feedback`
User feedback messages sent to the owner.

| Column | Type | Description |
|---|---|---|
| `user_id` | BIGINT FK | |
| `username` | TEXT | |
| `message` | TEXT | Feedback content |
| `submitted_at` | TIMESTAMPTZ | |

### `character_reports`
Flagged characters for owner review.

| Column | Type | Description |
|---|---|---|
| `reporter_id` | BIGINT FK | |
| `character_id` | BIGINT FK | |
| `reason` | TEXT | Reporter's reason |
| `reviewed` | BOOLEAN | Owner reviewed flag |

### `changelog`
Bot update announcements for `/whatsnew`.

| Column | Type | Description |
|---|---|---|
| `title` | TEXT | Short update title |
| `description` | TEXT | Details |
| `created_at` | TIMESTAMPTZ | |

---

## Redis Key Schema

| Key Pattern | Value | TTL | Purpose |
|---|---|---|---|
| `msg_count:<chat_id>` | integer | — | Message count per group |
| `spawn_threshold:<chat_id>` | integer | — | Next spawn trigger count |
| `active_spawn:<chat_id>` | JSON | 1h | Current spawned character |
| `guess_cd:<chat_id>:<user_id>` | "1" | 10s | Guess cooldown |
| `jiraya_enabled:<chat_id>` | "0"/"1" | — | Chatbot toggle per group |
| `jiraya_mode:<chat_id>` | mode string | — | Chatbot mode per group |
| `convo:<chat_id>:<user_id>` | JSON array | 1h | Conversation memory |
| `mood:<chat_id>` | mood string | 1h | Chat mood tracking |
| `gemini_usage:<user_id>` | integer | 24h | Daily Gemini call count |
| `together_usage:<user_id>` | integer | 24h | Daily Together AI count |
| `maintenance_mode` | "0"/"1" | — | Global maintenance flag |
