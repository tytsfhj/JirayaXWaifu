import logging
import random
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler
from bot.database import get_db
from bot.config import TRADE_TIMEOUT_SECONDS
from bot.utils.helpers import get_user, get_character
from bot.utils.decorators import maintenance_check, error_handler, registered_user

logger = logging.getLogger(__name__)

_pending_trades: dict = {}

CAPTCHA_OPTIONS = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣"]


def _gen_captcha():
    correct = random.choice(CAPTCHA_OPTIONS)
    options = random.sample(CAPTCHA_OPTIONS, 4)
    if correct not in options:
        options[0] = correct
    random.shuffle(options)
    return correct, options


@maintenance_check
@error_handler
@registered_user
async def trade_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message
    chat = update.effective_chat

    if chat.type == "private":
        await message.reply_text("Trades only work in group chats!")
        return

    # /trade @user <your_char_id> <their_char_id>
    if len(context.args) < 3:
        await message.reply_text(
            "Usage: `/trade @user <your_char_id> <their_char_id>`",
            parse_mode="Markdown",
        )
        return

    username = context.args[0].lstrip("@")
    your_id = context.args[1]
    their_id = context.args[2]

    if not your_id.isdigit() or not their_id.isdigit():
        await message.reply_text("❌ Character IDs must be numbers.")
        return

    your_char_id = int(your_id)
    their_char_id = int(their_id)

    db = get_db()
    target_res = db.table("users").select("*").eq("username", username).execute()
    if not target_res.data:
        await message.reply_text("❌ User not found. They must have started the bot.")
        return

    target = target_res.data[0]
    target_id = target["user_id"]

    if target_id == user.id:
        await message.reply_text("You can't trade with yourself!")
        return

    # Verify ownership
    your_uc = db.table("user_characters").select("*").eq("user_id", user.id).eq("character_id", your_char_id).execute()
    their_uc = db.table("user_characters").select("*").eq("user_id", target_id).eq("character_id", their_char_id).execute()

    if not your_uc.data:
        await message.reply_text(f"❌ You don't own character #{your_char_id}.")
        return
    if not their_uc.data:
        await message.reply_text(f"❌ {target.get('first_name', username)} doesn't own character #{their_char_id}.")
        return

    your_char = await get_character(your_char_id)
    their_char = await get_character(their_char_id)

    trade_key = f"trade:{user.id}:{target_id}:{your_char_id}:{their_char_id}"
    _pending_trades[trade_key] = {
        "offerer_id": user.id,
        "offerer_name": user.first_name,
        "target_id": target_id,
        "target_name": target.get("first_name", username),
        "your_char_id": your_char_id,
        "their_char_id": their_char_id,
        "chat_id": chat.id,
    }

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Accept Trade", callback_data=f"trade:accept:{trade_key}"),
            InlineKeyboardButton("❌ Decline",       callback_data=f"trade:decline:{trade_key}"),
        ]
    ])

    await message.reply_text(
        f"🔄 *Trade Proposal!*\n\n"
        f"**{user.first_name}** offers: `{your_char['name'] if your_char else your_char_id}` "
        f"({your_char['rarity'] if your_char else '?'})\n"
        f"**{target.get('first_name', username)}** gives: `{their_char['name'] if their_char else their_char_id}` "
        f"({their_char['rarity'] if their_char else '?'})\n\n"
        f"{target.get('first_name', username)}, accept this trade?",
        parse_mode="Markdown",
        reply_markup=keyboard,
    )

    context.job_queue.run_once(
        _trade_timeout,
        TRADE_TIMEOUT_SECONDS,
        data={"trade_key": trade_key, "offerer_id": user.id, "target_id": target_id},
        name=f"trade_timeout_{trade_key}",
    )


async def _trade_timeout(context):
    data = context.job.data
    trade_key = data["trade_key"]
    if trade_key in _pending_trades:
        trade = _pending_trades.pop(trade_key)
        try:
            await context.bot.send_message(
                chat_id=trade["chat_id"],
                text=f"⏰ Trade between {trade['offerer_name']} and {trade['target_name']} expired!",
            )
        except Exception:
            pass


@error_handler
async def trade_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    parts = query.data.split(":")
    action = parts[1]
    trade_key = ":".join(parts[2:])

    trade = _pending_trades.get(trade_key)
    if not trade:
        await query.edit_message_text("This trade has expired!")
        return

    if query.from_user.id != trade["target_id"]:
        await query.answer("This trade isn't for you!", show_alert=True)
        return

    if action == "decline":
        _pending_trades.pop(trade_key, None)
        await query.edit_message_text(
            f"❌ **{trade['target_name']}** declined the trade.",
            parse_mode="Markdown",
        )
        return

    if action == "accept":
        # Show captcha before finalizing
        correct, options = _gen_captcha()
        _pending_trades[trade_key]["captcha_answer"] = correct

        buttons = [
            InlineKeyboardButton(opt, callback_data=f"trade:captcha:{trade_key}:{opt}")
            for opt in options
        ]
        keyboard = InlineKeyboardMarkup([buttons])
        await query.edit_message_text(
            f"🛡️ *Anti-bot Captcha*\n\n"
            f"To confirm the trade, tap the correct emoji: **{correct}**",
            parse_mode="Markdown",
            reply_markup=keyboard,
        )

    elif action == "captcha":
        chosen = parts[-1]
        expected = _pending_trades[trade_key].get("captcha_answer")

        if chosen != expected:
            _pending_trades.pop(trade_key, None)
            await query.edit_message_text("❌ Wrong captcha! Trade cancelled to prevent bot abuse.")
            return

        trade = _pending_trades.pop(trade_key)
        db = get_db()

        offerer_uc = db.table("user_characters").select("id").eq("user_id", trade["offerer_id"]).eq("character_id", trade["your_char_id"]).execute()
        target_uc = db.table("user_characters").select("id").eq("user_id", trade["target_id"]).eq("character_id", trade["their_char_id"]).execute()

        if not offerer_uc.data or not target_uc.data:
            await query.edit_message_text("❌ Trade failed — one of the characters is no longer available.")
            return

        # Execute swap
        db.table("user_characters").update({"user_id": trade["target_id"]}).eq("id", offerer_uc.data[0]["id"]).execute()
        db.table("user_characters").update({"user_id": trade["offerer_id"]}).eq("id", target_uc.data[0]["id"]).execute()

        # Log trade
        db.table("trades").insert({
            "offerer_id": trade["offerer_id"],
            "target_id": trade["target_id"],
            "offerer_char_id": trade["your_char_id"],
            "target_char_id": trade["their_char_id"],
            "completed_at": datetime.utcnow().isoformat(),
        }).execute()

        your_char = await get_character(trade["your_char_id"])
        their_char = await get_character(trade["their_char_id"])

        await query.edit_message_text(
            f"✅ *Trade Completed!*\n\n"
            f"**{trade['offerer_name']}** received: {their_char['name'] if their_char else '?'}\n"
            f"**{trade['target_name']}** received: {your_char['name'] if your_char else '?'}\n\n"
            f"Enjoy your new characters! 🎴",
            parse_mode="Markdown",
        )


def get_handlers():
    return [
        CommandHandler("trade", trade_command),
        CallbackQueryHandler(trade_callback, pattern=r"^trade:(accept|decline|captcha):"),
    ]
