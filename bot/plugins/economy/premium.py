import logging
import re
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler
from bot.database import get_db
from bot.config import OWNER_ID
from bot.utils.helpers import get_user
from bot.utils.decorators import owner_only, error_handler, registered_user

logger = logging.getLogger(__name__)


def parse_duration(s: str) -> timedelta | None:
    m = re.match(r'^(\d+)([hHdDmM])$', s.strip())
    if not m:
        return None
    val = int(m.group(1))
    unit = m.group(2).lower()
    if unit == 'h':
        return timedelta(hours=val)
    elif unit == 'd':
        return timedelta(days=val)
    elif unit == 'm':
        return timedelta(days=val * 30)
    return None


async def _grant_premium(user_id: int, expires_at: datetime | None):
    db = get_db()
    existing = db.table("premium_memberships").select("id").eq("user_id", user_id).execute()
    data = {
        "user_id": user_id,
        "is_active": True,
        "granted_at": datetime.utcnow().isoformat(),
        "expires_at": expires_at.isoformat() if expires_at else None,
    }
    if existing.data:
        db.table("premium_memberships").update(data).eq("user_id", user_id).execute()
    else:
        db.table("premium_memberships").insert(data).execute()
    db.table("users").update({"is_premium": True}).eq("user_id", user_id).execute()


@owner_only
@error_handler
async def addpremium_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Grant premium: /addpremium @user <duration>  (e.g. 7d, 2h, 3m)"""
    if len(context.args) < 2:
        await update.effective_message.reply_text(
            "Usage: `/addpremium @user <duration>`\nDuration: 2h, 7d, 3m",
            parse_mode="Markdown",
        )
        return

    username = context.args[0].lstrip("@")
    duration_str = context.args[1]
    td = parse_duration(duration_str)
    if td is None:
        await update.effective_message.reply_text("❌ Invalid duration. Use like 2h, 7d, 3m.")
        return

    db = get_db()
    res = db.table("users").select("*").eq("username", username).execute()
    if not res.data:
        await update.effective_message.reply_text("❌ User not found.")
        return

    target = res.data[0]
    expires_at = datetime.utcnow() + td
    await _grant_premium(target["user_id"], expires_at)

    await update.effective_message.reply_text(
        f"✅ Premium granted to **{target.get('first_name', username)}**\n"
        f"Expires: {expires_at.strftime('%Y-%m-%d %H:%M UTC')}",
        parse_mode="Markdown",
    )
    try:
        await context.bot.send_message(
            chat_id=target["user_id"],
            text=f"⭐ You've been granted **Premium** by the bot owner!\nExpires: {expires_at.strftime('%Y-%m-%d %H:%M UTC')}",
            parse_mode="Markdown",
        )
    except Exception:
        pass


@owner_only
@error_handler
async def revokepremium_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.effective_message.reply_text("Usage: `/revokepremium @user`")
        return
    username = context.args[0].lstrip("@")
    db = get_db()
    res = db.table("users").select("*").eq("username", username).execute()
    if not res.data:
        await update.effective_message.reply_text("❌ User not found.")
        return
    target = res.data[0]
    db.table("premium_memberships").update({"is_active": False}).eq("user_id", target["user_id"]).execute()
    db.table("users").update({"is_premium": False}).eq("user_id", target["user_id"]).execute()
    await update.effective_message.reply_text(f"✅ Premium revoked from **{target.get('first_name', username)}**.")


@registered_user
@error_handler
async def requestpremium_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Approve 30d", callback_data=f"prem:approve:{user.id}:30d"),
            InlineKeyboardButton("❌ Deny",         callback_data=f"prem:deny:{user.id}"),
        ]
    ])
    await context.bot.send_message(
        chat_id=OWNER_ID,
        text=(
            f"⭐ *Premium Request*\n\n"
            f"User: [{user.first_name}](tg://user?id={user.id}) (ID: `{user.id}`)\n"
            f"Username: @{user.username or 'N/A'}"
        ),
        parse_mode="Markdown",
        reply_markup=keyboard,
    )
    await update.effective_message.reply_text(
        "✅ Your premium request has been sent to the owner! You'll be notified once approved."
    )


@error_handler
async def premium_request_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if query.from_user.id != OWNER_ID:
        await query.answer("Not your decision!", show_alert=True)
        return
    await query.answer()

    parts = query.data.split(":")
    action = parts[1]
    target_id = int(parts[2])

    if action == "approve":
        duration_str = parts[3] if len(parts) > 3 else "30d"
        td = parse_duration(duration_str) or timedelta(days=30)
        expires_at = datetime.utcnow() + td
        await _grant_premium(target_id, expires_at)
        await query.edit_message_text(f"✅ Premium approved for user {target_id} until {expires_at.strftime('%Y-%m-%d')}")
        try:
            await context.bot.send_message(
                chat_id=target_id,
                text=f"🎉 Your premium request was *approved!*\nExpires: {expires_at.strftime('%Y-%m-%d %H:%M UTC')}",
                parse_mode="Markdown",
            )
        except Exception:
            pass

    elif action == "deny":
        await query.edit_message_text(f"❌ Premium denied for user {target_id}")
        try:
            await context.bot.send_message(chat_id=target_id, text="😔 Your premium request was denied by the owner.")
        except Exception:
            pass


async def expire_premium_job(context):
    """Scheduled: expire premium memberships."""
    db = get_db()
    now = datetime.utcnow().isoformat()
    expired = (
        db.table("premium_memberships")
        .select("*")
        .eq("is_active", True)
        .lt("expires_at", now)
        .execute()
    )
    for record in (expired.data or []):
        db.table("premium_memberships").update({"is_active": False}).eq("id", record["id"]).execute()
        db.table("users").update({"is_premium": False}).eq("user_id", record["user_id"]).execute()
        try:
            await context.bot.send_message(
                chat_id=record["user_id"],
                text="😔 Your **Premium** membership has expired. Use /requestpremium to request renewal!",
                parse_mode="Markdown",
            )
        except Exception:
            pass
    if expired.data:
        logger.info(f"Expired {len(expired.data)} premium memberships")


def get_handlers():
    return [
        CommandHandler("addpremium", addpremium_command),
        CommandHandler("revokepremium", revokepremium_command),
        CommandHandler("requestpremium", requestpremium_command),
        CallbackQueryHandler(premium_request_callback, pattern=r"^prem:(approve|deny):\d+"),
    ]
