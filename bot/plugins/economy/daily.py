import logging
from datetime import datetime, timedelta
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from bot.database import get_db
from bot.config import DAILY_COINS_BASE, STREAK_BONUS_PER_DAY, MAX_STREAK_BONUS, OWNER_ID
from bot.utils.helpers import update_user_coins, get_user, is_premium, log_transaction
from bot.utils.decorators import maintenance_check, error_handler, registered_user

logger = logging.getLogger(__name__)


@maintenance_check
@error_handler
@registered_user
async def daily_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db = get_db()

    res = db.table("daily_rewards").select("*").eq("user_id", user.id).execute()
    now = datetime.utcnow()

    if res.data:
        record = res.data[0]
        last_claim = datetime.fromisoformat(record["last_claimed"].replace("Z", ""))
        next_claim = last_claim + timedelta(hours=24)

        if now < next_claim:
            remaining = next_claim - now
            hours = int(remaining.total_seconds() // 3600)
            minutes = int((remaining.total_seconds() % 3600) // 60)
            await update.effective_message.reply_text(
                f"⏳ You already claimed your daily reward!\n"
                f"Next claim in: **{hours}h {minutes}m**",
                parse_mode="Markdown",
            )
            return

        # Check streak
        streak = record.get("streak", 1)
        missed_day = now > last_claim + timedelta(hours=48)

        if missed_day:
            # Check for streak shield
            shield = db.table("user_items").select("*").eq("user_id", user.id).eq("item_type", "streak_shield").gt("quantity", 0).execute()
            if shield.data:
                # Consume shield
                new_qty = shield.data[0]["quantity"] - 1
                if new_qty <= 0:
                    db.table("user_items").delete().eq("id", shield.data[0]["id"]).execute()
                else:
                    db.table("user_items").update({"quantity": new_qty}).eq("id", shield.data[0]["id"]).execute()
                shield_used = True
            else:
                streak = 1
                shield_used = False
        else:
            streak += 1
            shield_used = False

        db.table("daily_rewards").update({
            "last_claimed": now.isoformat(),
            "streak": streak,
        }).eq("user_id", user.id).execute()

    else:
        streak = 1
        shield_used = False
        db.table("daily_rewards").insert({
            "user_id": user.id,
            "last_claimed": now.isoformat(),
            "streak": streak,
        }).execute()

    premium = await is_premium(user.id)
    streak_bonus = min(streak * STREAK_BONUS_PER_DAY, MAX_STREAK_BONUS)
    base = DAILY_COINS_BASE
    if premium:
        base *= 2
    total = base + streak_bonus

    await update_user_coins(user.id, total)
    await log_transaction(user.id, total, "daily_reward")

    shield_text = "\n🛡️ *Streak Shield activated! Streak preserved!*" if shield_used else ""
    streak_fire = "🔥" * min(streak, 10)
    await update.effective_message.reply_text(
        f"💰 *Daily Reward Claimed!*\n\n"
        f"{streak_fire} Streak: **{streak} days**\n"
        f"Base: {base} coins\n"
        f"Streak bonus: +{streak_bonus} coins\n"
        f"{'⭐ Premium 2x active!' if premium else ''}\n"
        f"**Total: {total} coins!**{shield_text}",
        parse_mode="Markdown",
    )


@maintenance_check
@error_handler
@registered_user
async def streak_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db = get_db()
    res = db.table("daily_rewards").select("*").eq("user_id", user.id).execute()

    if not res.data:
        await update.effective_message.reply_text(
            "You haven't claimed your first daily reward yet! Use /daily to start."
        )
        return

    record = res.data[0]
    streak = record.get("streak", 0)
    last_claimed = record.get("last_claimed", "Never")

    shield_res = db.table("user_items").select("quantity").eq("user_id", user.id).eq("item_type", "streak_shield").execute()
    shields = shield_res.data[0]["quantity"] if shield_res.data else 0

    streak_fire = "🔥" * min(streak, 10)
    await update.effective_message.reply_text(
        f"🔥 *Your Streak Stats*\n\n"
        f"{streak_fire} Current streak: **{streak} days**\n"
        f"🛡️ Streak shields: **{shields}**\n"
        f"Last claimed: {last_claimed[:10] if last_claimed else 'Never'}",
        parse_mode="Markdown",
    )


def get_handlers():
    return [
        CommandHandler("daily", daily_command),
        CommandHandler("streak", streak_command),
    ]
