import logging
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from bot.database import get_db
from bot.config import OWNER_ID
from bot.utils.decorators import maintenance_check, error_handler, registered_user

logger = logging.getLogger(__name__)


@maintenance_check
@error_handler
@registered_user
async def feedback_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not context.args:
        await update.effective_message.reply_text(
            "Usage: `/feedback <your message>`\n\nYour feedback goes directly to the bot owner!",
            parse_mode="Markdown",
        )
        return

    text = " ".join(context.args)
    db = get_db()
    db.table("feedback").insert({
        "user_id": user.id,
        "username": user.username or "",
        "message": text,
    }).execute()

    try:
        await context.bot.send_message(
            chat_id=OWNER_ID,
            text=(
                f"📬 *New Feedback!*\n\n"
                f"From: [{user.first_name}](tg://user?id={user.id}) (@{user.username or 'N/A'})\n"
                f"ID: `{user.id}`\n\n"
                f"Message:\n{text}"
            ),
            parse_mode="Markdown",
        )
    except Exception as e:
        logger.error(f"Could not forward feedback to owner: {e}")

    await update.effective_message.reply_text(
        "✅ Your feedback has been sent to the owner! Thank you 🙏"
    )


@maintenance_check
@error_handler
@registered_user
async def reportchar_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if len(context.args) < 2 or not context.args[0].isdigit():
        await update.effective_message.reply_text(
            "Usage: `/reportchar <char_id> <reason>`",
            parse_mode="Markdown",
        )
        return

    char_id = int(context.args[0])
    reason = " ".join(context.args[1:])

    db = get_db()
    db.table("character_reports").insert({
        "reporter_id": user.id,
        "character_id": char_id,
        "reason": reason,
    }).execute()

    try:
        await context.bot.send_message(
            chat_id=OWNER_ID,
            text=(
                f"🚩 *Character Report*\n\n"
                f"Reporter: [{user.first_name}](tg://user?id={user.id})\n"
                f"Character ID: `{char_id}`\n"
                f"Reason: {reason}"
            ),
            parse_mode="Markdown",
        )
    except Exception:
        pass

    await update.effective_message.reply_text("✅ Report submitted! The owner will review it.")


@maintenance_check
@error_handler
async def whatsnew_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = get_db()
    res = db.table("changelog").select("*").order("created_at", desc=True).limit(5).execute()

    if not res.data:
        await update.effective_message.reply_text("📋 No changelog entries yet!")
        return

    lines = ["📋 *What's New — Recent Changes:*\n"]
    for entry in res.data:
        date = entry.get("created_at", "")[:10]
        lines.append(f"**[{date}]** {entry.get('title', '')}\n_{entry.get('description', '')}_\n")

    await update.effective_message.reply_text("\n".join(lines), parse_mode="Markdown")


def get_handlers():
    return [
        CommandHandler("feedback", feedback_command),
        CommandHandler("reportchar", reportchar_command),
        CommandHandler("whatsnew", whatsnew_command),
    ]
