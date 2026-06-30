import logging
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from bot.database import get_db
from bot.utils.helpers import get_user, update_user_coins, get_character, log_transaction
from bot.utils.decorators import maintenance_check, error_handler, registered_user

logger = logging.getLogger(__name__)


@maintenance_check
@error_handler
@registered_user
async def gift_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message

    if not context.args or len(context.args) < 2:
        await message.reply_text(
            "Usage:\n"
            "`/gift @user <amount>` — Gift coins\n"
            "`/gift @user char:<id>` — Gift a character",
            parse_mode="Markdown",
        )
        return

    # Resolve target user
    target = None
    if message.reply_to_message:
        target = message.reply_to_message.from_user
        gift_arg = context.args[0]
    else:
        username = context.args[0].lstrip("@")
        gift_arg = context.args[1] if len(context.args) > 1 else ""
        db = get_db()
        res = db.table("users").select("*").eq("username", username).execute()
        if not res.data:
            await message.reply_text("❌ User not found. They must have started the bot first.")
            return
        target_data = res.data[0]
        target_id = target_data["user_id"]
        target_name = target_data.get("first_name", username)

        # Gift coins
        if gift_arg.isdigit():
            amount = int(gift_arg)
            if amount <= 0:
                await message.reply_text("❌ Amount must be positive.")
                return
            user_data = await get_user(user.id)
            if not user_data:
                return
            if user_data["coins"] < amount:
                await message.reply_text(f"❌ Not enough coins! You have {user_data['coins']}.")
                return
            await update_user_coins(user.id, -amount)
            await update_user_coins(target_id, amount)
            await log_transaction(user.id, -amount, f"gift_to_{target_id}")
            await log_transaction(target_id, amount, f"gift_from_{user.id}")
            await message.reply_text(
                f"🎁 Gifted **{amount} coins** to {target_name}!",
                parse_mode="Markdown",
            )
            return

        # Gift character
        if gift_arg.startswith("char:"):
            char_id = int(gift_arg.split(":")[1])
            db = get_db()
            uc = db.table("user_characters").select("*").eq("user_id", user.id).eq("character_id", char_id).execute()
            if not uc.data:
                await message.reply_text("❌ You don't own that character.")
                return
            char = await get_character(char_id)
            # Transfer
            db.table("user_characters").delete().eq("id", uc.data[0]["id"]).execute()
            db.table("user_characters").insert({"user_id": target_id, "character_id": char_id, "level": 1}).execute()
            await message.reply_text(
                f"🎁 Gifted **{char['name'] if char else 'character'}** to {target_name}!",
                parse_mode="Markdown",
            )
            return

    await message.reply_text("❌ Invalid gift format. Use `/gift @user <coins>` or `/gift @user char:<id>`")


def get_handlers():
    return [CommandHandler("gift", gift_command)]
