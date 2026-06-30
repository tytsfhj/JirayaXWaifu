import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler
from bot.database import get_db
from bot.config import RARITY_TIERS, OWNER_ID
from bot.utils.helpers import (
    get_user_collection, get_character, format_rarity,
    get_user, get_next_rarity, update_user_coins, add_to_owner_collection,
    log_transaction,
)
from bot.utils.decorators import maintenance_check, error_handler, registered_user

logger = logging.getLogger(__name__)

PAGE_SIZE = 10


@maintenance_check
@error_handler
@registered_user
async def harem_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    args = context.args
    page = int(args[0]) - 1 if args and args[0].isdigit() else 0

    collection = await get_user_collection(user.id)
    total = len(collection)

    if not collection:
        await update.effective_message.reply_text(
            "😢 Your harem is empty! Go catch some characters in groups!"
        )
        return

    start = page * PAGE_SIZE
    end = start + PAGE_SIZE
    page_items = collection[start:end]
    total_pages = (total + PAGE_SIZE - 1) // PAGE_SIZE

    lines = [f"🎴 *{user.first_name}'s Collection* ({total} characters)\n"]
    for uc in page_items:
        char = uc.get("characters") or {}
        rarity_emoji = RARITY_TIERS.get(char.get("rarity", "Common"), {}).get("emoji", "⚪")
        lines.append(
            f"`{char.get('id', '?'):>5}` {rarity_emoji} **{char.get('name', 'Unknown')}** "
            f"— Lv.{uc.get('level', 1)} ❤️{uc.get('affection', 0)}"
        )

    text = "\n".join(lines)

    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton("◀️ Prev", callback_data=f"harem:{user.id}:{page-1}"))
    if end < total:
        nav_buttons.append(InlineKeyboardButton("Next ▶️", callback_data=f"harem:{user.id}:{page+1}"))

    keyboard = InlineKeyboardMarkup([nav_buttons]) if nav_buttons else None
    await update.effective_message.reply_text(
        text, parse_mode="Markdown", reply_markup=keyboard
    )


@maintenance_check
@error_handler
@registered_user
async def char_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("Usage: `/char <character_id>`", parse_mode="Markdown")
        return

    char_id = int(context.args[0])
    char = await get_character(char_id)
    if not char:
        await update.effective_message.reply_text("❌ Character not found.")
        return

    rarity = char.get("rarity", "Common")
    rarity_emoji = RARITY_TIERS[rarity]["emoji"]

    text = (
        f"🎴 *{char['name']}*\n\n"
        f"📺 Series: {char.get('series', 'Unknown')}\n"
        f"{rarity_emoji} Rarity: {rarity}\n"
        f"👤 Gender: {char.get('gender', 'Unknown').title()}\n\n"
        f"📖 *Lore:*\n_{char.get('lore', 'No lore yet.')}_"
    )

    if char.get("image_url"):
        await update.effective_message.reply_photo(
            photo=char["image_url"],
            caption=text,
            parse_mode="Markdown",
        )
    else:
        await update.effective_message.reply_text(text, parse_mode="Markdown")


@maintenance_check
@error_handler
@registered_user
async def fuse_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if len(context.args) < 3:
        await update.effective_message.reply_text(
            "Usage: `/fuse <id1> <id2> <id3>` — Combine 3 same-rarity characters into a higher rarity!",
            parse_mode="Markdown",
        )
        return

    ids = []
    for a in context.args[:3]:
        if not a.isdigit():
            await update.effective_message.reply_text("❌ All IDs must be numbers.")
            return
        ids.append(int(a))

    if len(set(ids)) != 3:
        await update.effective_message.reply_text("❌ All 3 characters must be different!")
        return

    db = get_db()
    chars = []
    for cid in ids:
        res = (
            db.table("user_characters")
            .select("*, characters(*)")
            .eq("user_id", user.id)
            .eq("character_id", cid)
            .execute()
        )
        if not res.data:
            await update.effective_message.reply_text(f"❌ You don't own character #{cid}.")
            return
        chars.append(res.data[0])

    rarities = [c["characters"]["rarity"] for c in chars]
    if len(set(rarities)) != 1:
        await update.effective_message.reply_text(
            "❌ All 3 characters must be the same rarity for fusion!"
        )
        return

    current_rarity = rarities[0]
    next_rarity = get_next_rarity(current_rarity)
    if not next_rarity:
        await update.effective_message.reply_text(
            "❌ Mythic characters are already at max rarity — they can't be fused further!"
        )
        return

    # Consume the 3 characters
    for uc in chars:
        db.table("user_characters").delete().eq("id", uc["id"]).execute()

    # Get a random character of next rarity
    from bot.utils.helpers import get_random_character
    new_char = await get_random_character(rarity=next_rarity)

    if not new_char:
        # Generate one if none available
        from bot.plugins.characters.ai_gen import generate_character
        new_char = await generate_character(rarity=next_rarity)

    if not new_char:
        await update.effective_message.reply_text(
            "⚠️ Fusion failed — no characters of the target rarity available. Your characters were returned."
        )
        for uc in chars:
            db.table("user_characters").insert({
                "user_id": user.id,
                "character_id": uc["character_id"],
                "level": uc["level"],
            }).execute()
        return

    db.table("user_characters").insert({
        "user_id": user.id,
        "character_id": new_char["id"],
        "level": 1,
        "affection": 0,
    }).execute()

    rarity_emoji = RARITY_TIERS[next_rarity]["emoji"]
    await update.effective_message.reply_text(
        f"✨ *Fusion successful!*\n\n"
        f"3x {current_rarity} → {rarity_emoji} **{next_rarity}**\n\n"
        f"You obtained: **{new_char['name']}** from _{new_char.get('series', 'Unknown')}_!",
        parse_mode="Markdown",
    )


@maintenance_check
@error_handler
@registered_user
async def levelup_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("Usage: `/levelup <char_id>`", parse_mode="Markdown")
        return

    char_id = int(context.args[0])
    db = get_db()
    uc_res = (
        db.table("user_characters")
        .select("*")
        .eq("user_id", user.id)
        .eq("character_id", char_id)
        .execute()
    )
    if not uc_res.data:
        await update.effective_message.reply_text("❌ You don't own that character.")
        return

    uc = uc_res.data[0]
    level = uc.get("level", 1)
    cost = level * 50

    user_data = await get_user(user.id)
    if not user_data:
        return

    if user.id != OWNER_ID and user_data["coins"] < cost:
        await update.effective_message.reply_text(
            f"❌ Not enough coins! Leveling up costs {cost} coins. You have {user_data['coins']}."
        )
        return

    new_level = level + 1
    db.table("user_characters").update({"level": new_level}).eq("id", uc["id"]).execute()
    await update_user_coins(user.id, -cost)
    await log_transaction(user.id, -cost, f"levelup_{char_id}")

    char = await get_character(char_id)
    await update.effective_message.reply_text(
        f"⬆️ *Level Up!*\n\n"
        f"**{char['name'] if char else 'Character'}** is now Lv.{new_level}!\n"
        f"💰 -{cost} coins",
        parse_mode="Markdown",
    )


async def harem_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    _, target_user_id, page_str = query.data.split(":")
    target_user_id = int(target_user_id)
    page = int(page_str)

    if query.from_user.id != target_user_id:
        await query.answer("This isn't your collection!", show_alert=True)
        return

    collection = await get_user_collection(target_user_id)
    total = len(collection)
    start = page * PAGE_SIZE
    end = start + PAGE_SIZE
    page_items = collection[start:end]
    total_pages = (total + PAGE_SIZE - 1) // PAGE_SIZE

    lines = [f"🎴 *Collection* ({total} characters) — Page {page+1}/{total_pages}\n"]
    for uc in page_items:
        char = uc.get("characters") or {}
        rarity_emoji = RARITY_TIERS.get(char.get("rarity", "Common"), {}).get("emoji", "⚪")
        lines.append(
            f"`{char.get('id', '?'):>5}` {rarity_emoji} **{char.get('name', 'Unknown')}** "
            f"— Lv.{uc.get('level', 1)}"
        )

    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton("◀️ Prev", callback_data=f"harem:{target_user_id}:{page-1}"))
    if end < total:
        nav_buttons.append(InlineKeyboardButton("Next ▶️", callback_data=f"harem:{target_user_id}:{page+1}"))

    keyboard = InlineKeyboardMarkup([nav_buttons]) if nav_buttons else None
    await query.edit_message_text("\n".join(lines), parse_mode="Markdown", reply_markup=keyboard)


def get_handlers():
    return [
        CommandHandler("harem", harem_command),
        CommandHandler("char", char_command),
        CommandHandler("fuse", fuse_command),
        CommandHandler("levelup", levelup_command),
        CallbackQueryHandler(harem_callback, pattern=r"^harem:\d+:\d+$"),
    ]
