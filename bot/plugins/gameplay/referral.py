import logging
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from bot.database import get_db
from bot.utils.helpers import update_user_coins, log_transaction, ensure_user_registered
from bot.utils.decorators import maintenance_check, error_handler, registered_user

logger = logging.getLogger(__name__)

REFERRAL_BONUS = 200
REFERREE_BONUS = 100


@maintenance_check
@error_handler
@registered_user
async def referral_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message

    bot_username = (await context.bot.get_me()).username
    ref_link = f"https://t.me/{bot_username}?start=ref_{user.id}"

    db = get_db()
    res = db.table("referrals").select("*", count="exact").eq("referrer_id", user.id).execute()
    total = res.count or 0

    await message.reply_text(
        f"🔗 *Your Referral Link:*\n\n"
        f"`{ref_link}`\n\n"
        f"Share this link! When a new user starts the bot through it:\n"
        f"• You get: 💰 {REFERRAL_BONUS} coins\n"
        f"• They get: 💰 {REFERREE_BONUS} coins\n\n"
        f"📊 Total referrals: **{total}**",
        parse_mode="Markdown",
    )


async def process_referral(new_user_id: int, referrer_id: int, context):
    """Called when a new user starts with a referral code."""
    if new_user_id == referrer_id:
        return

    db = get_db()
    # Check if already referred
    existing = db.table("referrals").select("id").eq("referred_id", new_user_id).execute()
    if existing.data:
        return

    db.table("referrals").insert({
        "referrer_id": referrer_id,
        "referred_id": new_user_id,
    }).execute()

    await update_user_coins(referrer_id, REFERRAL_BONUS)
    await update_user_coins(new_user_id, REFERREE_BONUS)
    await log_transaction(referrer_id, REFERRAL_BONUS, f"referral_{new_user_id}")
    await log_transaction(new_user_id, REFERREE_BONUS, f"referred_by_{referrer_id}")

    try:
        await context.bot.send_message(
            chat_id=referrer_id,
            text=f"🎉 Someone used your referral link! You earned {REFERRAL_BONUS} coins!",
        )
    except Exception:
        pass


def get_handlers():
    return [CommandHandler("referral", referral_command)]
