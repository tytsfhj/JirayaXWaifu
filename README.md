# 🐸 Jiraya X Waifu Bot

A complete, production-ready Telegram waifu/husbando collector game bot with an integrated AI chatbot personality based on **Jiraya from Naruto**.

---

## Features

- 🎴 **6-tier character collection** (Common → Mythic) with spawning, guessing, fusion, and leveling
- 🤖 **AI chatbot** powered by Gemini (Normal/Sage/Story/Pervy modes, conversation memory)
- 🎨 **AI character generation** using Together AI (FLUX.1-schnell-Free) — auto-grows the pool
- ⚔️ **Duel system** with rarity-weighted probability
- 🔄 **Trade system** with anti-bot captcha
- 💰 **Full economy**: daily rewards, streaks, shop, gacha with pity system, auctions, gifts
- 🎯 **Bounty system**: auto-generated daily/weekly/monthly bounties
- 🏆 **Progression**: ranks, achievements, leaderboard, prestige, weekly tournament
- 👑 **Strict role separation**: Owner / Sudo / Group Owner / Regular User
- 📋 **Button-navigated menus** (AnnieXMusic-style edit-in-place navigation)

---

## Tech Stack

| Component | Technology |
|---|---|
| Framework | python-telegram-bot v20.7 (async, webhook/polling) |
| Database | Supabase (PostgreSQL) via supabase-py |
| Cache | Redis (redis.asyncio) |
| AI Chatbot | Google Gemini (gemini-2.0-flash / gemini-2.5-pro fallback) |
| Image Gen | Together AI (FLUX.1-schnell-Free) |
| Name Matching | fuzzywuzzy + python-Levenshtein |

---

## Quick Start

### 1. Prerequisites

- Python 3.11+
- A Supabase project ([supabase.com](https://supabase.com))
- A Redis instance (local, Upstash, etc.)
- A Telegram bot token from [@BotFather](https://t.me/BotFather)
- Google Gemini API key ([aistudio.google.com](https://aistudio.google.com))
- Together AI API key ([api.together.xyz](https://api.together.xyz))

### 2. Clone and Install

```bash
git clone <your-repo>
cd jiraya-waifu-bot
pip install -r requirements.txt
```

### 3. Configure Environment

```bash
cp sample.env .env
# Edit .env and fill in all required values
```

Required variables:

| Variable | Description |
|---|---|
| `BOT_TOKEN` | Telegram bot token from @BotFather |
| `OWNER_ID` | Your numeric Telegram user ID |
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_KEY` | Supabase anon or service-role key |
| `REDIS_URL` | Redis connection URL |
| `GEMINI_API_KEY` | Google Gemini API key |
| ~~`TOGETHER_API_KEY`~~ | Removed — Pollinations.ai needs no key |
| `SUPPORT_CHAT` | Support group username or chat ID |
| `LOG_CHANNEL` | Channel ID for error logs (bot must be admin) |

Optional:

| Variable | Default | Description |
|---|---|---|
| `WEBHOOK_URL` | (empty) | HTTPS URL for webhook mode; leave empty for polling |
| `PORT` | 8443 | Port for webhook listener |

### 4. Set Up Supabase

1. Go to your Supabase project → **SQL Editor**
2. Run `migrations/001_initial_schema.sql` first
3. Run `migrations/002_functions.sql`

Or the bot will attempt to run these automatically on startup via Supabase RPC.

### 5. Seed the Database

```bash
python seed.py
```

This creates:
- 23 starter characters across all rarity tiers
- Default shop items
- Registers the owner user

### 6. Run the Bot

**Development (polling mode):**
```bash
python run.py
```

**Production (webhook mode):**
```bash
# Set WEBHOOK_URL and PORT in your .env first
python run.py
```

---

## Project Structure

```
jiraya-waifu-bot/
├── run.py                      # Entry point
├── bot/
│   ├── main.py                 # App builder, handler registration, jobs
│   ├── config.py               # All configuration and constants
│   ├── database.py             # Supabase client + migrations runner
│   ├── cache.py                # Redis helpers
│   ├── logger.py               # Structured logging (file + Telegram channel)
│   ├── plugins/
│   │   ├── characters/
│   │   │   ├── spawn.py        # Message counting + character spawning
│   │   │   ├── collection.py   # /harem, /char, /fuse, /levelup
│   │   │   ├── admin_chars.py  # /uploadchar (admin only)
│   │   │   └── ai_gen.py       # Gemini + Together AI character generation
│   │   ├── economy/
│   │   │   ├── daily.py        # /daily, /streak
│   │   │   ├── shop.py         # /shop, /addshopitem, /removeshopitem
│   │   │   ├── gacha.py        # /gacha with pity system
│   │   │   ├── gift.py         # /gift
│   │   │   └── premium.py      # /addpremium, /revokepremium, /requestpremium
│   │   ├── duel/
│   │   │   └── duel.py         # /duel with rarity-weighted probability
│   │   ├── trade/
│   │   │   └── trade.py        # /trade with captcha verification
│   │   ├── gameplay/
│   │   │   ├── wishlist.py     # /wish
│   │   │   ├── bounty.py       # Bounty system + /bounty
│   │   │   ├── auction.py      # /auction
│   │   │   └── referral.py     # /referral
│   │   ├── progression/
│   │   │   ├── quests.py       # /quest + daily quest tracking
│   │   │   ├── achievements.py # /achievements + badge awarding
│   │   │   ├── leaderboard.py  # /leaderboard (global + group)
│   │   │   └── profile.py      # /profile, /prestige
│   │   ├── chatbot/
│   │   │   └── jiraya.py       # AI chatbot, /prophecy, /notebook, /setmode
│   │   ├── admin/
│   │   │   └── admin.py        # Owner + sudo admin commands
│   │   └── groups/
│   │       ├── start.py        # /start, /help, menu navigation
│   │       ├── feedback.py     # /feedback, /reportchar, /whatsnew
│   │       └── tournament.py   # Weekly tournament jobs
│   └── utils/
│       ├── decorators.py       # @owner_only, @sudo_or_owner, @maintenance_check, etc.
│       ├── helpers.py          # Shared DB/game utility functions
│       └── inline/
│           ├── start.py        # Start/menu keyboard builders
│           └── help.py         # Help keyboard builders + content
├── migrations/
│   ├── 001_initial_schema.sql  # Full DB schema
│   └── 002_functions.sql       # Supabase RPC helpers
├── seed.py                     # Seed script for starter data
├── requirements.txt
├── sample.env                  # Template environment file
├── SCHEMA.md                   # Full schema documentation
└── README.md                   # This file
```

---

## Role System

| Role | Commands |
|---|---|
| **Bot Owner** | All commands including `/givecoin`, `/givechar`, `/addpremium`, `/addsudo`, `/ban`, `/broadcast`, `/uploadchar`, `/maintenance`, `/setbounty`, shop management |
| **Sudo User** | `/ban`, `/unban`, `/broadcast`, `/uploadchar`, `/setbounty` |
| **Group Owner** | `/jiraya on\|off`, `/setmode <mode>` |
| **Regular User** | All gameplay commands |

All role checks are enforced **server-side** at the handler level — not just hidden in the UI.

---

## Scheduled Jobs

| Job | Interval | Description |
|---|---|---|
| Auto character generation | Every 5 min | Generates new waifus/husbandos via AI |
| Premium expiry check | Every hour | Expires memberships, notifies users |
| Bounty generation | Every hour | Creates daily/weekly/monthly bounties |
| Auction settlement | Every 15 min | Settles expired auctions, pays winners |
| Weekly tournament | Every Monday 09:00 UTC | Awards top group guesser |
| Weekly activity report | Every Monday 10:00 UTC | Posts group summary |
| Inactivity reminders | Daily 12:00 UTC | DMs inactive users (3+ days) |

---

## Webhook vs Polling

- **Polling** (default, no `WEBHOOK_URL`): easiest for development. Set up nothing extra.
- **Webhook**: set `WEBHOOK_URL` to your HTTPS server URL. The bot will register the webhook automatically on startup. Requires a valid SSL certificate on your domain.

---

## Adding New Characters

**Via command (admin):**
```
/uploadchar
```
Then follow the prompts: image → name → series → rarity → lore.

**Via seed script:** Add entries to `STARTER_CHARACTERS` in `seed.py` and re-run.

**Automatically:** The bot generates 1-2 new characters every 5 minutes using Gemini + Together AI.

---

## Health Check

The bot logs its startup sequence clearly:
```
Starting Jiraya X Waifu Bot...
Registered N handlers
All scheduled jobs registered
Post-init complete
```

For external health monitoring, check that the bot responds to `/start` in private chat.
