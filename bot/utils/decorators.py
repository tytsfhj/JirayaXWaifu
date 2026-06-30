import functools
import logging
from telegram import Update
from telegram.ext import ContextTypes
from bot.config import OWNER_ID
from bot.logger import log_error

logger = logging.getLogger(__name__)


def owner_only(func):
    @functools.wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user = update.effective_user
        if not user or user.id != OWNER_ID:
            await update.effective_message.reply_text(
                "🚫 This command is for the bot owner only."
            )
            return
        return await func(update, context, *args, **kwargs)
    return wrapper


def sudo_or_owner(func):
    @functools.wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user = update.effective_user
        if not user:
            return
        if user.id == OWNER_ID:
            return await func(update, context, *args, **kwargs)
        from bot.database import get_db
        db = get_db()
        res = db.table("sudo_users").select("user_id").eq("user_id", user.id).execute()
        if not res.data:
            await update.effective_message.reply_text(
                "🚫 This command requires sudo privileges."
            )
            return
        return await func(update, context, *args, **kwargs)
    return wrapper


def group_owner_only(func):
    @functools.wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user = update.effective_user
        chat = update.effective_chat
        if not user or not chat:
            return
        if user.id == OWNER_ID:
            return await func(update, context, *args, **kwargs)
        try:
            member = await context.bot.get_chat_member(chat.id, user.id)
            if member.status not in ("creator",):
                await update.effective_message.reply_text(
                    "🚫 Only the group owner can use this command."
                )
                return
        except Exception:
            await update.effective_message.reply_text("Could not verify group ownership.")
            return
        return await func(update, context, *args, **kwargs)
    return wrapper


def maintenance_check(func):
    @functools.wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user = update.effective_user
        if user and user.id == OWNER_ID:
            return await func(update, context, *args, **kwargs)
        from bot.cache import redis_get
        maintenance = await redis_get("maintenance_mode")
        if maintenance == "1":
            await update.effective_message.reply_text(
                "🐸 Jiraya's busy training somewhere in the wilderness, bhai!\n"
                "Come back later — the Sage needs his peace. 🏔️"
            )
            return
        return await func(update, context, *args, **kwargs)
    return wrapper


def error_handler(func):
    @functools.wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        try:
            return await func(update, context, *args, **kwargs)
        except Exception as e:
            user_id = update.effective_user.id if update.effective_user else None
            chat_id = update.effective_chat.id if update.effective_chat else None
            await log_error(func.__name__, user_id, chat_id, e)
            try:
                await update.effective_message.reply_text(
                    "⚠️ Something went wrong. The error has been logged."
                )
            except Exception:
                pass
    return wrapper


def registered_user(func):
    """Ensure user is registered in DB before proceeding."""
    @functools.wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user = update.effective_user
        if user:
            from bot.utils.helpers import ensure_user_registered
            await ensure_user_registered(user)
        return await func(update, context, *args, **kwargs)
    return wrapper
