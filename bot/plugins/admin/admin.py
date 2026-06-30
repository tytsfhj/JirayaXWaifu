import logging
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from bot.database import get_db
from bot.config import OWNER_ID
from bot.utils.helpers import update_user_coins, log_transaction, get_character, add_to_owner_collection
from bot.utils.decorators import owner_only, sudo_or_owner, error_handler
from bot.cache import redis_set, redis_get

logger = logging.getLogger(__name__)


@owner_only
@error_handler
async def givecoin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Owner: /givecoin @user <amount>"""
    if len(context.args) < 2:
        await update.effective_message.reply_text("Usage: `/givecoin @user <amount>`", parse_mode="Markdown")
        return

    username = context.args[0].lstrip("@")
    if not context.args[1].isdigit():
        await update.effective_message.reply_text("❌ Amount must be a number.")
        return

    amount = int(context.args[1])
    db = get_db()
    res = db.table("users").select("*").eq("username", username).execute()
    if not res.data:
        await update.effective_message.reply_text("❌ User not found.")
        return

    target = res.data[0]
    await update_user_coins(target["user_id"], amount)
    await log_transaction(target["user_id"], amount, f"owner_grant_{OWNER_ID}")

    await update.effective_message.reply_text(
        f"✅ Granted {amount} coins to **{target.get('first_name', username)}**",
        parse_mode="Markdown",
    )


@owner_only
@error_handler
async def givechar_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Owner: /givechar @user <char_id> — copies char to user AND keeps in owner's collection"""
    if len(context.args) < 2 or not context.args[1].isdigit():
        await update.effective_message.reply_text("Usage: `/givechar @user <char_id>`", parse_mode="Markdown")
        return

    username = context.args[0].lstrip("@")
    char_id = int(context.args[1])

    db = get_db()
    target_res = db.table("users").select("*").eq("username", username).execute()
    if not target_res.data:
        await update.effective_message.reply_text("❌ User not found.")
        return

    target = target_res.data[0]
    char = await get_character(char_id)
    if not char:
        await update.effective_message.reply_text("❌ Character not found.")
        return

    # Give to target (copy, not move)
    existing = db.table("user_characters").select("id").eq("user_id", target["user_id"]).eq("character_id", char_id).execute()
    if not existing.data:
        db.table("user_characters").insert({"user_id": target["user_id"], "character_id": char_id, "level": 1}).execute()

    # Owner keeps their copy too
    await add_to_owner_collection(char_id)

    await update.effective_message.reply_text(
        f"✅ **{char['name']}** given to **{target.get('first_name', username)}**\n"
        f"_(Character remains in your collection too)_",
        parse_mode="Markdown",
    )


@owner_only
@error_handler
async def addsudo_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.effective_message.reply_text("Usage: `/addsudo @user`")
        return
    username = context.args[0].lstrip("@")
    db = get_db()
    res = db.table("users").select("*").eq("username", username).execute()
    if not res.data:
        await update.effective_message.reply_text("❌ User not found.")
        return
    target = res.data[0]
    try:
        db.table("sudo_users").insert({"user_id": target["user_id"]}).execute()
    except Exception:
        pass
    await update.effective_message.reply_text(f"✅ **{target.get('first_name', username)}** is now a sudo user.", parse_mode="Markdown")


@owner_only
@error_handler
async def removesudo_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.effective_message.reply_text("Usage: `/removesudo @user`")
        return
    username = context.args[0].lstrip("@")
    db = get_db()
    res = db.table("users").select("*").eq("username", username).execute()
    if not res.data:
        await update.effective_message.reply_text("❌ User not found.")
        return
    target = res.data[0]
    db.table("sudo_users").delete().eq("user_id", target["user_id"]).execute()
    await update.effective_message.reply_text(f"✅ **{target.get('first_name', username)}** removed from sudo.", parse_mode="Markdown")


@sudo_or_owner
@error_handler
async def ban_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.effective_message.reply_text("Usage: `/ban @user`")
        return
    username = context.args[0].lstrip("@")
    db = get_db()
    res = db.table("users").select("*").eq("username", username).execute()
    if not res.data:
        await update.effective_message.reply_text("❌ User not found.")
        return
    target = res.data[0]
    if target["user_id"] == OWNER_ID:
        await update.effective_message.reply_text("❌ Cannot ban the owner!")
        return
    db.table("users").update({"is_banned": True}).eq("user_id", target["user_id"]).execute()
    await update.effective_message.reply_text(f"🚫 **{target.get('first_name', username)}** has been banned.", parse_mode="Markdown")


@sudo_or_owner
@error_handler
async def unban_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.effective_message.reply_text("Usage: `/unban @user`")
        return
    username = context.args[0].lstrip("@")
    db = get_db()
    res = db.table("users").select("*").eq("username", username).execute()
    if not res.data:
        await update.effective_message.reply_text("❌ User not found.")
        return
    target = res.data[0]
    db.table("users").update({"is_banned": False}).eq("user_id", target["user_id"]).execute()
    await update.effective_message.reply_text(f"✅ **{target.get('first_name', username)}** has been unbanned.", parse_mode="Markdown")


@sudo_or_owner
@error_handler
async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.effective_message.reply_text("Usage: `/broadcast <message>`")
        return
    text = " ".join(context.args)
    db = get_db()
    users = db.table("users").select("user_id").eq("is_banned", False).execute()

    sent = 0
    failed = 0
    for u in (users.data or []):
        try:
            await context.bot.send_message(chat_id=u["user_id"], text=f"📢 *Broadcast:*\n\n{text}", parse_mode="Markdown")
            sent += 1
        except Exception:
            failed += 1

    await update.effective_message.reply_text(f"✅ Broadcast sent: {sent} delivered, {failed} failed.")


@owner_only
@error_handler
async def maintenance_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.effective_message.reply_text("Usage: `/maintenance on|off`")
        return
    state = context.args[0].lower()
    if state == "on":
        await redis_set("maintenance_mode", "1")
        await update.effective_message.reply_text("🔧 Maintenance mode ON. Only owner can use commands.")
    elif state == "off":
        await redis_set("maintenance_mode", "0")
        await update.effective_message.reply_text("✅ Maintenance mode OFF. Bot is back online!")
    else:
        await update.effective_message.reply_text("Usage: `/maintenance on|off`")


@owner_only
@error_handler
async def setbounty_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Manual bounty override: /setbounty <char_id> <prize>"""
    if len(context.args) < 2 or not context.args[0].isdigit() or not context.args[1].isdigit():
        await update.effective_message.reply_text("Usage: `/setbounty <char_id> <prize_coins>`")
        return

    from datetime import datetime, timedelta
    char_id = int(context.args[0])
    prize = int(context.args[1])
    char = await get_character(char_id)
    if not char:
        await update.effective_message.reply_text("❌ Character not found.")
        return

    db = get_db()
    expires = (datetime.utcnow() + timedelta(days=1)).isoformat()
    db.table("bounties").insert({
        "bounty_type": "manual",
        "target_char_id": char_id,
        "target_rarity": char["rarity"],
        "prize_coins": prize,
        "is_active": True,
        "expires_at": expires,
        "created_at": datetime.utcnow().isoformat(),
    }).execute()

    await update.effective_message.reply_text(
        f"🎯 Manual bounty set!\n**{char['name']}** — {prize} coins prize",
        parse_mode="Markdown",
    )


def get_handlers():
    return [
        CommandHandler("givecoin", givecoin_command),
        CommandHandler("givechar", givechar_command),
        CommandHandler("addsudo", addsudo_command),
        CommandHandler("removesudo", removesudo_command),
        CommandHandler("ban", ban_command),
        CommandHandler("unban", unban_command),
        CommandHandler("broadcast", broadcast_command),
        CommandHandler("maintenance", maintenance_command),
        CommandHandler("setbounty", setbounty_command),
    ]
