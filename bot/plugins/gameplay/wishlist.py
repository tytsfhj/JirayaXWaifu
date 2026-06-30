import logging
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from bot.database import get_db
from bot.config import RARITY_TIERS
from bot.utils.helpers import get_character
from bot.utils.decorators import maintenance_check, error_handler, registered_user

logger = logging.getLogger(__name__)


@maintenance_check
@error_handler
@registered_user
async def wish_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message

    if not context.args:
        await message.reply_text(
            "Usage:\n"
            "`/wish add <char_id>` — Add to wishlist\n"
            "`/wish remove <char_id>` — Remove from wishlist\n"
            "`/wish list` — View your wishlist",
            parse_mode="Markdown",
        )
        return

    action = context.args[0].lower()
    db = get_db()

    if action == "list":
        res = db.table("wishlists").select("*, characters(*)").eq("user_id", user.id).execute()
        if not res.data:
            await message.reply_text("📋 Your wishlist is empty!")
            return
        lines = ["📋 *Your Wishlist:*\n"]
        for w in res.data:
            char = w.get("characters") or {}
            rarity = char.get("rarity", "Common")
            emoji = RARITY_TIERS.get(rarity, {}).get("emoji", "⚪")
            lines.append(f"`{char.get('id', '?')}` {emoji} **{char.get('name', 'Unknown')}** — {rarity}")
        await message.reply_text("\n".join(lines), parse_mode="Markdown")

    elif action == "add":
        if len(context.args) < 2 or not context.args[1].isdigit():
            await message.reply_text("Usage: `/wish add <char_id>`")
            return
        char_id = int(context.args[1])
        char = await get_character(char_id)
        if not char:
            await message.reply_text("❌ Character not found.")
            return

        existing = db.table("wishlists").select("id").eq("user_id", user.id).eq("character_id", char_id).execute()
        if existing.data:
            await message.reply_text("Already on your wishlist!")
            return

        count = db.table("wishlists").select("id", count="exact").eq("user_id", user.id).execute()
        if count.count and count.count >= 20:
            await message.reply_text("❌ Wishlist full! (Max 20 characters). Remove one first.")
            return

        db.table("wishlists").insert({"user_id": user.id, "character_id": char_id}).execute()
        await message.reply_text(f"⭐ Added **{char['name']}** to your wishlist!", parse_mode="Markdown")

    elif action == "remove":
        if len(context.args) < 2 or not context.args[1].isdigit():
            await message.reply_text("Usage: `/wish remove <char_id>`")
            return
        char_id = int(context.args[1])
        db.table("wishlists").delete().eq("user_id", user.id).eq("character_id", char_id).execute()
        await message.reply_text("✅ Removed from wishlist.")

    else:
        await message.reply_text("Use: `/wish add <id>`, `/wish remove <id>`, or `/wish list`")


def get_handlers():
    return [CommandHandler("wish", wish_command)]
