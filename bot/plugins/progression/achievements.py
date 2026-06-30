import logging
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from bot.database import get_db
from bot.utils.decorators import maintenance_check, error_handler, registered_user

logger = logging.getLogger(__name__)

ACHIEVEMENT_DEFS = [
    {"key": "first_catch",    "name": "First Catch!",        "description": "Catch your first character",             "emoji": "🎴"},
    {"key": "ten_chars",      "name": "Collector",           "description": "Own 10 characters",                      "emoji": "📚"},
    {"key": "fifty_chars",    "name": "Harem Master",        "description": "Own 50 characters",                      "emoji": "👑"},
    {"key": "hundred_chars",  "name": "Legendary Collector", "description": "Own 100 characters",                     "emoji": "🏆"},
    {"key": "first_mythic",   "name": "Touched by Gods",     "description": "Obtain a Mythic character",              "emoji": "🔴"},
    {"key": "first_legendary","name": "Legend",              "description": "Obtain a Legendary character",           "emoji": "🟡"},
    {"key": "duel_win_10",    "name": "Duelist",             "description": "Win 10 duels",                           "emoji": "⚔️"},
    {"key": "duel_win_50",    "name": "Warlord",             "description": "Win 50 duels",                           "emoji": "🗡️"},
    {"key": "quest_10",       "name": "Taskmaster",          "description": "Complete 10 daily quests",               "emoji": "📋"},
    {"key": "streak_7",       "name": "Devoted",             "description": "Maintain a 7-day daily streak",          "emoji": "🔥"},
    {"key": "streak_30",      "name": "Faithful",            "description": "Maintain a 30-day daily streak",         "emoji": "💎"},
    {"key": "prestige",       "name": "Prestige",            "description": "Completed your first prestige reset",    "emoji": "⭐"},
]


async def check_achievements(user_id: int):
    """Check and award any newly earned achievements."""
    db = get_db()

    collection_res = db.table("user_characters").select("id, characters(rarity)", count="exact").eq("user_id", user_id).execute()
    collection_count = collection_res.count or 0
    rarities = [(uc.get("characters") or {}).get("rarity") for uc in (collection_res.data or [])]

    duel_res = db.table("duel_stats").select("wins").eq("user_id", user_id).execute()
    wins = duel_res.data[0]["wins"] if duel_res.data else 0

    quest_res = db.table("quests").select("id", count="exact").eq("user_id", user_id).eq("completed", True).execute()
    quest_count = quest_res.count or 0

    streak_res = db.table("daily_rewards").select("streak").eq("user_id", user_id).execute()
    streak = streak_res.data[0]["streak"] if streak_res.data else 0

    earned = db.table("user_achievements").select("achievement_key").eq("user_id", user_id).execute()
    earned_keys = {a["achievement_key"] for a in (earned.data or [])}

    to_award = []

    checks = {
        "first_catch":     collection_count >= 1,
        "ten_chars":       collection_count >= 10,
        "fifty_chars":     collection_count >= 50,
        "hundred_chars":   collection_count >= 100,
        "first_legendary": "Legendary" in rarities or "Mythic" in rarities,
        "first_mythic":    "Mythic" in rarities,
        "duel_win_10":     wins >= 10,
        "duel_win_50":     wins >= 50,
        "quest_10":        quest_count >= 10,
        "streak_7":        streak >= 7,
        "streak_30":       streak >= 30,
    }

    for key, condition in checks.items():
        if condition and key not in earned_keys:
            to_award.append(key)

    for key in to_award:
        db.table("user_achievements").insert({
            "user_id": user_id,
            "achievement_key": key,
        }).execute()

        ach = next((a for a in ACHIEVEMENT_DEFS if a["key"] == key), None)
        if ach:
            try:
                from bot.config import BOT_TOKEN
                from telegram import Bot
                bot = Bot(token=BOT_TOKEN)
                await bot.send_message(
                    chat_id=user_id,
                    text=f"🏅 *Achievement Unlocked!*\n\n{ach['emoji']} **{ach['name']}**\n_{ach['description']}_",
                    parse_mode="Markdown",
                )
            except Exception:
                pass


@maintenance_check
@error_handler
@registered_user
async def achievements_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db = get_db()

    earned = db.table("user_achievements").select("achievement_key, earned_at").eq("user_id", user.id).execute()
    earned_map = {a["achievement_key"]: a.get("earned_at", "") for a in (earned.data or [])}

    lines = ["🏅 *Your Achievements:*\n"]
    for ach in ACHIEVEMENT_DEFS:
        if ach["key"] in earned_map:
            lines.append(f"✅ {ach['emoji']} **{ach['name']}** — {ach['description']}")
        else:
            lines.append(f"🔒 {ach['emoji']} {ach['name']} — _{ach['description']}_")

    earned_count = len(earned_map)
    total = len(ACHIEVEMENT_DEFS)
    lines.append(f"\n📊 {earned_count}/{total} achievements earned")

    await update.effective_message.reply_text("\n".join(lines), parse_mode="Markdown")


def get_handlers():
    return [CommandHandler("achievements", achievements_command)]
