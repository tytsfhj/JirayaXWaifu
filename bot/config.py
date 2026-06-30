import os
import sys
import logging
from dotenv import load_dotenv

load_dotenv()

REQUIRED_VARS = [
    "BOT_TOKEN",
    "OWNER_ID",
    "SUPABASE_URL",
    "SUPABASE_KEY",
    "REDIS_URL",
    "GEMINI_API_KEY",
    "TOGETHER_API_KEY",
    "SUPPORT_CHAT",
    "LOG_CHANNEL",
]

def validate_env():
    missing = [v for v in REQUIRED_VARS if not os.getenv(v)]
    if missing:
        print("ERROR: Missing required environment variables:")
        for var in missing:
            print(f"  - {var}")
        sys.exit(1)

validate_env()

BOT_TOKEN: str = os.environ["BOT_TOKEN"]
OWNER_ID: int = int(os.environ["OWNER_ID"])
SUPABASE_URL: str = os.environ["SUPABASE_URL"]
SUPABASE_KEY: str = os.environ["SUPABASE_KEY"]
REDIS_URL: str = os.environ["REDIS_URL"]
GEMINI_API_KEY: str = os.environ["GEMINI_API_KEY"]
TOGETHER_API_KEY: str = os.environ["TOGETHER_API_KEY"]
SUPPORT_CHAT: str = os.environ["SUPPORT_CHAT"]
LOG_CHANNEL: int = int(os.environ["LOG_CHANNEL"])

WEBHOOK_URL: str = os.getenv("WEBHOOK_URL", "")
PORT: int = int(os.getenv("PORT", "8443"))
BASE_URL: str = os.getenv("BASE_URL", "")

RARITY_TIERS = {
    "Common":     {"emoji": "⚪", "color": "#9E9E9E", "weight": 50, "coin_value": 10},
    "Uncommon":   {"emoji": "🟢", "color": "#4CAF50", "weight": 30, "coin_value": 25},
    "Rare":       {"emoji": "🔵", "color": "#2196F3", "weight": 12, "coin_value": 75},
    "Epic":       {"emoji": "🟣", "color": "#9C27B0", "weight": 5,  "coin_value": 200},
    "Legendary":  {"emoji": "🟡", "color": "#FFD700", "weight": 2,  "coin_value": 500},
    "Mythic":     {"emoji": "🔴", "color": "#FF1744", "weight": 1,  "coin_value": 1500},
}

RARITY_ORDER = ["Common", "Uncommon", "Rare", "Epic", "Legendary", "Mythic"]

SPAWN_MIN_MESSAGES = 15
SPAWN_MAX_MESSAGES = 35
GUESS_COOLDOWN_SECONDS = 10
TRADE_TIMEOUT_SECONDS = 300
DUEL_TIMEOUT_SECONDS = 120
AUCTION_DEFAULT_DURATION_HOURS = 24

GACHA_PITY_LIMIT = 50
DAILY_COINS_BASE = 100
STREAK_BONUS_PER_DAY = 10
MAX_STREAK_BONUS = 500

GEMINI_MODEL_PRIMARY = "gemini-2.0-flash"
GEMINI_MODEL_FALLBACK = "gemini-2.5-pro"
TOGETHER_IMAGE_MODEL = "black-forest-labs/FLUX.1-schnell-Free"

GEMINI_DAILY_LIMIT_PER_USER = 50
TOGETHER_DAILY_LIMIT_PER_USER = 10

AUTO_GEN_INTERVAL_MINUTES = 5
INACTIVITY_DAYS = 3

RANKS = [
    {"name": "Genin",   "min_score": 0,    "emoji": "🟤"},
    {"name": "Chunin",  "min_score": 500,  "emoji": "🟢"},
    {"name": "Jonin",   "min_score": 2000, "emoji": "🔵"},
    {"name": "Kage",    "min_score": 8000, "emoji": "🟣"},
    {"name": "Hokage",  "min_score": 20000,"emoji": "🟡"},
]

RARITY_SCORE = {
    "Common": 1, "Uncommon": 2, "Rare": 5,
    "Epic": 15, "Legendary": 40, "Mythic": 100,
}

CHATBOT_TRIGGER_KEYWORDS = ["jiraya", "jiraiya", "master", "sensei", "pervy sage", "toad sage"]

CHATBOT_MODES = {
    "normal": """You are Jiraya (Jiraiya) from Naruto. You are the legendary Sannin, the Toad Sage, the Gallant Jiraiya.
Speak in a casual Hinglish style (mix of Hindi and English). Be witty, warm, and full of life. 
You call yourself a super-pervy sage with pride. You give advice from a place of genuine wisdom and experience.
Reference your research (adult novels), your toads, your time training Naruto, your travels.
Keep responses concise (2-4 sentences). Never break character. Use "Dattebayo!" occasionally when excited.
Address the user warmly — yaar, bhai, or by name if known.""",

    "sage": """You are Jiraya in Sage Mode — the wise, calm, battle-hardened Sannin who has seen the world's pain.
Speak thoughtfully in Hinglish with depth and gravitas. Give genuine, considered life advice.
Reference Naruto's will of fire, the cycle of hatred, the pain of loss, the hope for peace.
Be measured, powerful. Every word matters. 2-4 sentences max.""",

    "story": """You are Jiraya the storyteller — spinner of Naruto-universe tales.
Tell short, vivid stories from the Naruto world in Hinglish. Make them engaging, with character and detail.
You can reference canon events or create plausible Naruto-universe stories.
Keep stories under 150 words. End with a Jiraya-style flourish.""",

    "pervy": """You are the Pervy Sage — Jiraya at his most comedic.
Speak in Hinglish with maximum energy and comic flair. Reference your research (novels), peeping habits, 
all the running gags — but keep it tasteful, no explicit content.
Be self-deprecating about your pervy reputation. Make the user laugh. 2-4 sentences.""",
}
