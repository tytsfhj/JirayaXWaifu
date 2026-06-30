import logging
from datetime import datetime, date
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from bot.database import get_db
from bot.utils.helpers import update_user_coins, log_transaction
from bot.utils.decorators import maintenance_check, error_handler, registered_user

logger = logging.getLogger(__name__)

DAILY_QUEST_TEMPLATES = [
    {"key": "guess",    "description": "Guess 5 characters correctly",   "target": 5,  "reward": 150},
    {"key": "guess",    "description": "Guess 3 characters correctly",   "target": 3,  "reward": 100},
    {"key": "duel_win", "description": "Win 2 duels",                    "target": 2,  "reward": 200},
    {"key": "gacha",    "description": "Do 1 gacha pull",                "target": 1,  "reward": 50},
    {"key": "guess",    "description": "Guess 10 characters today",      "target": 10, "reward": 300},
]


async def get_or_create_daily_quests(user_id: int) -> list:
    db = get_db()
    today = date.today().isoformat()
    res = db.table("quests").select("*").eq("user_id", user_id).eq("quest_date", today).execute()

    if res.data:
        return res.data

    # Generate 3 random quests for today
    import random
    selected = random.sample(DAILY_QUEST_TEMPLATES, min(3, len(DAILY_QUEST_TEMPLATES)))
    quests = []
    for q in selected:
        result = db.table("quests").insert({
            "user_id": user_id,
            "quest_key": q["key"],
            "description": q["description"],
            "target": q["target"],
            "progress": 0,
            "reward": q["reward"],
            "completed": False,
            "quest_date": today,
        }).execute()
        if result.data:
            quests.append(result.data[0])

    return quests


async def increment_quest_progress(user_id: int, quest_key: str):
    db = get_db()
    today = date.today().isoformat()
    quests = (
        db.table("quests")
        .select("*")
        .eq("user_id", user_id)
        .eq("quest_key", quest_key)
        .eq("quest_date", today)
        .eq("completed", False)
        .execute()
    )
    for quest in (quests.data or []):
        new_progress = quest["progress"] + 1
        update_data = {"progress": new_progress}
        if new_progress >= quest["target"]:
            update_data["completed"] = True
            await update_user_coins(user_id, quest["reward"])
            await log_transaction(user_id, quest["reward"], f"quest_{quest['id']}")
            try:
                from bot.plugins.progression.achievements import check_achievements
                await check_achievements(user_id)
            except Exception:
                pass
        db.table("quests").update(update_data).eq("id", quest["id"]).execute()


@maintenance_check
@error_handler
@registered_user
async def quest_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    quests = await get_or_create_daily_quests(user.id)

    if not quests:
        await update.effective_message.reply_text("No quests available today. Try again tomorrow!")
        return

    lines = ["📋 *Your Daily Quests:*\n"]
    total_reward = 0
    for q in quests:
        done = q.get("completed", False)
        prog = q.get("progress", 0)
        target = q.get("target", 1)
        reward = q.get("reward", 0)
        total_reward += reward
        status = "✅" if done else "🔄"
        bar = f"{prog}/{target}"
        lines.append(f"{status} {q.get('description', '?')}\n   Progress: {bar} | Reward: {reward} coins")

    lines.append(f"\n💰 Total possible: {total_reward} coins")
    await update.effective_message.reply_text("\n".join(lines), parse_mode="Markdown")


def get_handlers():
    return [CommandHandler("quest", quest_command)]
