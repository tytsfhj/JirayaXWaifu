import logging
import io
from datetime import datetime
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from bot.database import get_db
from bot.config import RARITY_TIERS, RANKS, OWNER_ID
from bot.utils.helpers import (
    get_user, get_user_collection, get_user_rank, is_premium, calculate_rarity_score
)
from bot.utils.decorators import maintenance_check, error_handler, registered_user

logger = logging.getLogger(__name__)


def _rank_progress(score: int) -> tuple[dict, dict | None, int]:
    current = RANKS[0]
    next_rank = None
    for i, rank in enumerate(RANKS):
        if score >= rank["min_score"]:
            current = rank
            next_rank = RANKS[i + 1] if i + 1 < len(RANKS) else None
    return current, next_rank, score


@maintenance_check
@error_handler
@registered_user
async def profile_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message

    target_user = user
    if context.args and update.message and update.message.reply_to_message:
        target_user = update.message.reply_to_message.from_user

    user_data = await get_user(target_user.id)
    if not user_data:
        await message.reply_text("❌ User not found.")
        return

    collection = await get_user_collection(target_user.id)
    score = await calculate_rarity_score(target_user.id)
    current_rank, next_rank, _ = _rank_progress(score)

    db = get_db()

    # Duel stats
    duel_res = db.table("duel_stats").select("*").eq("user_id", target_user.id).execute()
    duel_data = duel_res.data[0] if duel_res.data else {"total_duels": 0, "wins": 0}
    win_rate = (duel_data["wins"] / duel_data["total_duels"] * 100) if duel_data["total_duels"] > 0 else 0

    # Achievements
    ach_res = db.table("user_achievements").select("achievement_key", count="exact").eq("user_id", target_user.id).execute()
    ach_count = ach_res.count or 0

    # Premium status
    premium = await is_premium(target_user.id)

    # Rarity breakdown
    rarity_counts: dict[str, int] = {}
    for uc in collection:
        char = uc.get("characters") or {}
        r = char.get("rarity", "Common")
        rarity_counts[r] = rarity_counts.get(r, 0) + 1

    rarity_lines = []
    for rarity, info in RARITY_TIERS.items():
        cnt = rarity_counts.get(rarity, 0)
        if cnt > 0:
            rarity_lines.append(f"  {info['emoji']} {rarity}: {cnt}")

    owner_badge = "👑 Owner" if target_user.id == OWNER_ID else ""
    premium_badge = "⭐ Premium" if premium else ""
    badges_line = " | ".join(b for b in [owner_badge, premium_badge] if b)

    next_rank_text = (
        f"Next: {next_rank['emoji']} {next_rank['name']} ({next_rank['min_score'] - score} score needed)"
        if next_rank else "🏆 Max Rank Reached!"
    )

    profile_text = (
        f"👤 *{target_user.first_name}'s Profile*\n"
        f"{badges_line}\n\n"
        f"{'─' * 25}\n"
        f"🏅 Rank: {current_rank['emoji']} **{current_rank['name']}**\n"
        f"📊 Rarity Score: {score}\n"
        f"📈 {next_rank_text}\n\n"
        f"💰 Coins: **{user_data.get('coins', 0):,}**\n"
        f"🎴 Collection: **{len(collection)}** characters\n"
        f"⚔️ Duels: {duel_data['wins']}W / {duel_data['total_duels']}T ({win_rate:.0f}% win rate)\n"
        f"🏅 Achievements: {ach_count}\n\n"
        f"*Collection breakdown:*\n"
        + ("\n".join(rarity_lines) if rarity_lines else "  Empty collection")
    )

    await message.reply_text(profile_text, parse_mode="Markdown")


@maintenance_check
@error_handler
@registered_user
async def prestige_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message

    score = await calculate_rarity_score(user.id)
    if score < RANKS[-1]["min_score"]:
        await message.reply_text(
            f"❌ You must reach **{RANKS[-1]['name']}** rank to prestige!\n"
            f"Current score: {score} / {RANKS[-1]['min_score']}",
            parse_mode="Markdown",
        )
        return

    db = get_db()
    existing = db.table("user_achievements").select("id").eq("user_id", user.id).eq("achievement_key", "prestige").execute()
    prestige_count = len(existing.data) if existing.data else 0

    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⭐ Confirm Prestige", callback_data=f"prestige:confirm:{user.id}"),
            InlineKeyboardButton("❌ Cancel", callback_data="prestige:cancel"),
        ]
    ])

    await message.reply_text(
        f"⭐ *Prestige Reset*\n\n"
        f"This will:\n"
        f"• ✅ Award you a permanent **Prestige Badge** (⭐ #{prestige_count + 1})\n"
        f"• ✅ Give +{(prestige_count + 1) * 5}% permanent coin earn bonus\n"
        f"• ❌ **RESET** your rank back to Genin\n"
        f"• ❌ **CLEAR** your entire character collection\n\n"
        f"⚠️ This cannot be undone! Are you sure?",
        parse_mode="Markdown",
        reply_markup=keyboard,
    )


async def prestige_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "prestige:cancel":
        await query.edit_message_text("✅ Prestige cancelled. Your collection is safe!")
        return

    parts = query.data.split(":")
    if parts[1] == "confirm":
        user_id = int(parts[2])
        if query.from_user.id != user_id:
            await query.answer("This isn't your prestige!", show_alert=True)
            return

        db = get_db()
        # Delete collection
        db.table("user_characters").delete().eq("user_id", user_id).execute()
        # Reset rank
        db.table("users").update({"rank": "Genin"}).eq("user_id", user_id).execute()
        # Award prestige achievement
        db.table("user_achievements").insert({"user_id": user_id, "achievement_key": "prestige"}).execute()

        await query.edit_message_text(
            "⭐ *Prestige Complete!*\n\n"
            "Your collection has been reset. A Prestige Badge has been added to your profile.\n"
            "The journey begins again, Genin... 🥷",
            parse_mode="Markdown",
        )


from telegram.ext import CallbackQueryHandler

def get_handlers():
    return [
        CommandHandler("profile", profile_command),
        CommandHandler("prestige", prestige_command),
        CallbackQueryHandler(prestige_callback, pattern=r"^prestige:"),
    ]
