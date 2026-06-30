import logging
import random
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler
from bot.database import get_db
from bot.config import RARITY_SCORE, RARITY_TIERS, OWNER_ID, DUEL_TIMEOUT_SECONDS
from bot.utils.helpers import get_user, update_user_coins, log_transaction, is_premium
from bot.utils.decorators import maintenance_check, error_handler, registered_user

logger = logging.getLogger(__name__)

_pending_duels: dict = {}


def _calc_win_chance(score_a: int, score_b: int) -> float:
    """Return win probability for A. Never 0 or 1."""
    total = score_a + score_b
    if total == 0:
        return 0.5
    raw = score_a / total
    return max(0.05, min(0.95, raw))


async def _get_collection_score(user_id: int) -> int:
    db = get_db()
    res = db.table("user_characters").select("*, characters(rarity)").eq("user_id", user_id).execute()
    total = 0
    for uc in (res.data or []):
        rarity = (uc.get("characters") or {}).get("rarity", "Common")
        total += RARITY_SCORE.get(rarity, 1) * uc.get("level", 1)
    return total


@maintenance_check
@error_handler
@registered_user
async def duel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message
    chat = update.effective_chat

    if chat.type == "private":
        await message.reply_text("Duels only work in group chats!")
        return

    target = None
    if message.reply_to_message:
        target = message.reply_to_message.from_user
    elif context.args:
        username = context.args[0].lstrip("@")
        db = get_db()
        res = db.table("users").select("user_id, first_name, username").eq("username", username).execute()
        if res.data:
            d = res.data[0]
            class FakeUser:
                id = d["user_id"]
                first_name = d.get("first_name", username)
                username = d.get("username", "")
                is_bot = False
            target = FakeUser()

    if not target:
        await message.reply_text("Reply to a user or use `/duel @username` to challenge someone!", parse_mode="Markdown")
        return

    if target.id == user.id:
        await message.reply_text("You can't duel yourself, bhai! 😄")
        return

    if target.is_bot:
        await message.reply_text("Can't duel a bot!")
        return

    duel_key = f"{chat.id}:{user.id}:{target.id}"
    _pending_duels[duel_key] = {
        "challenger_id": user.id,
        "challenger_name": user.first_name,
        "target_id": target.id,
        "target_name": target.first_name,
        "chat_id": chat.id,
    }

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⚔️ Accept", callback_data=f"duel:accept:{duel_key}"),
            InlineKeyboardButton("❌ Decline", callback_data=f"duel:decline:{duel_key}"),
        ]
    ])

    msg = await message.reply_text(
        f"⚔️ **{user.first_name}** challenges **{target.first_name}** to a duel!\n\n"
        f"{target.first_name}, do you accept?",
        parse_mode="Markdown",
        reply_markup=keyboard,
    )

    context.job_queue.run_once(
        _duel_timeout,
        DUEL_TIMEOUT_SECONDS,
        data={"duel_key": duel_key, "chat_id": chat.id, "message_id": msg.message_id},
        name=f"duel_timeout_{duel_key}",
    )


async def _duel_timeout(context: ContextTypes.DEFAULT_TYPE):
    data = context.job.data
    duel_key = data["duel_key"]
    if duel_key in _pending_duels:
        _pending_duels.pop(duel_key, None)
        try:
            await context.bot.edit_message_text(
                chat_id=data["chat_id"],
                message_id=data["message_id"],
                text="⚔️ Duel challenge expired — no response! 😴",
            )
        except Exception:
            pass


@error_handler
async def duel_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    parts = query.data.split(":")
    action = parts[1]
    duel_key = ":".join(parts[2:])

    duel = _pending_duels.get(duel_key)
    if not duel:
        await query.edit_message_text("This duel has expired!")
        return

    if action == "decline":
        if query.from_user.id != duel["target_id"]:
            await query.answer("Not your duel to decline!", show_alert=True)
            return
        _pending_duels.pop(duel_key, None)
        await query.edit_message_text(
            f"❌ **{duel['target_name']}** declined the duel.",
            parse_mode="Markdown",
        )
        return

    if action == "accept":
        if query.from_user.id != duel["target_id"]:
            await query.answer("Not your duel to accept!", show_alert=True)
            return
        _pending_duels.pop(duel_key, None)

        # Execute duel
        score_a = await _get_collection_score(duel["challenger_id"])
        score_b = await _get_collection_score(duel["target_id"])

        win_chance_a = _calc_win_chance(score_a, score_b)
        challenger_wins = random.random() < win_chance_a

        winner_id = duel["challenger_id"] if challenger_wins else duel["target_id"]
        loser_id = duel["target_id"] if challenger_wins else duel["challenger_id"]
        winner_name = duel["challenger_name"] if challenger_wins else duel["target_name"]
        loser_name = duel["target_name"] if challenger_wins else duel["challenger_name"]

        prize = random.randint(50, 200)
        await update_user_coins(winner_id, prize)
        await log_transaction(winner_id, prize, f"duel_win_vs_{loser_id}")

        win_pct = int(win_chance_a * 100) if challenger_wins else int((1 - win_chance_a) * 100)

        await query.edit_message_text(
            f"⚔️ *DUEL RESULT!*\n\n"
            f"🏆 **{winner_name}** wins!\n"
            f"💀 {loser_name} is defeated.\n\n"
            f"📊 Win probability: {win_pct}%\n"
            f"💰 Prize: +{prize} coins",
            parse_mode="Markdown",
        )

        # Update duel stats
        db = get_db()
        for uid, won in [(winner_id, True), (loser_id, False)]:
            res = db.table("duel_stats").select("*").eq("user_id", uid).execute()
            if res.data:
                d = res.data[0]
                update_data = {
                    "total_duels": d["total_duels"] + 1,
                    "wins": d["wins"] + (1 if won else 0),
                }
                db.table("duel_stats").update(update_data).eq("user_id", uid).execute()
            else:
                db.table("duel_stats").insert({
                    "user_id": uid,
                    "total_duels": 1,
                    "wins": 1 if won else 0,
                }).execute()

        # Quest progress
        try:
            from bot.plugins.progression.quests import increment_quest_progress
            await increment_quest_progress(winner_id, "duel_win")
        except Exception:
            pass


def get_handlers():
    return [
        CommandHandler("duel", duel_command),
        CallbackQueryHandler(duel_callback, pattern=r"^duel:(accept|decline):"),
    ]
