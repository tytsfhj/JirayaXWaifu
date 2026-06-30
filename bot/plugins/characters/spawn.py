import io
import logging
import random

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.ext import ContextTypes, CommandHandler, MessageHandler, filters

from bot.cache import (
    get_message_count, increment_message_count, reset_message_count,
    get_spawn_threshold, set_spawn_threshold, get_active_spawn, set_active_spawn,
    clear_active_spawn, check_cooldown,
)
from bot.database import get_db
from bot.config import (
    SPAWN_MIN_MESSAGES, SPAWN_MAX_MESSAGES, RARITY_TIERS, OWNER_ID,
)
from bot.utils.helpers import (
    get_random_character, ensure_user_registered, format_rarity,
    update_user_coins, update_user_rank, add_to_owner_collection, log_transaction,
    is_premium,
)
from bot.utils.decorators import maintenance_check, error_handler, registered_user

logger = logging.getLogger(__name__)


def _new_threshold() -> int:
    return random.randint(SPAWN_MIN_MESSAGES, SPAWN_MAX_MESSAGES)


async def _try_spawn(chat_id: int, context: ContextTypes.DEFAULT_TYPE):
    from bot.plugins.characters.ai_gen import generate_character, fetch_image_bytes

    char = await get_random_character(exclude_event=False)
    if not char:
        logger.info("No characters in DB — triggering auto-generation")
        char = await generate_character()
        if not char:
            logger.warning("Auto-generation also failed; skipping spawn")
            return

    spawn_data = {
        "char_id": char["id"],
        "name": char["name"],
        "rarity": char["rarity"],
        "image_url": char.get("image_url", ""),
        "series": char.get("series", "Unknown"),
        "lore": char.get("lore", ""),
    }
    await set_active_spawn(chat_id, spawn_data)

    rarity_emoji = RARITY_TIERS[char["rarity"]]["emoji"]
    caption = (
        f"✨ *A wild character appeared!*\n\n"
        f"Series: ||{char.get('series', '???')}||\n"
        f"Rarity: {rarity_emoji} ||{char['rarity']}||\n\n"
        f"🔍 Use `/guess <name>` to catch them!"
    )

    try:
        # Try image bytes already attached from generation
        image_bytes: bytes | None = char.get("_image_bytes")

        # If no in-memory bytes and no stored URL, try to fetch fresh
        if not image_bytes and not char.get("image_url"):
            status_msg = await context.bot.send_message(
                chat_id=chat_id,
                text="🎨 Generating waifu art... please wait!",
            )
            image_prompt = (
                f"Beautiful anime character {char['name']} from {char.get('series', 'anime')}, "
                f"high quality digital art, detailed illustration"
            )
            image_bytes = await fetch_image_bytes(image_prompt)
            try:
                await status_msg.delete()
            except Exception:
                pass

        if image_bytes:
            photo_file = InputFile(io.BytesIO(image_bytes), filename="waifu.jpg")
            await context.bot.send_photo(
                chat_id=chat_id,
                photo=photo_file,
                caption=caption,
                parse_mode="MarkdownV2",
            )
        elif char.get("image_url"):
            await context.bot.send_photo(
                chat_id=chat_id,
                photo=char["image_url"],
                caption=caption,
                parse_mode="MarkdownV2",
            )
        else:
            # Fallback: text-only spawn
            await context.bot.send_message(
                chat_id=chat_id,
                text=(
                    f"✨ *A wild character appeared\\!*\n\n"
                    f"Rarity: {rarity_emoji} ||{char['rarity']}||\n\n"
                    f"🔍 Use `/guess <name>` to catch them\\!"
                ),
                parse_mode="MarkdownV2",
            )
    except Exception as e:
        logger.error(f"Failed to send spawn message to {chat_id}: {e}")


@maintenance_check
@error_handler
async def message_counter(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Count messages and trigger spawns."""
    chat = update.effective_chat
    if not chat or chat.type == "private":
        return

    chat_id = chat.id

    # Register group
    db = get_db()
    try:
        db.table("groups").upsert({
            "chat_id": chat_id,
            "title": chat.title or "",
        }).execute()
    except Exception:
        pass

    count = await increment_message_count(chat_id)
    threshold = await get_spawn_threshold(chat_id)
    if threshold is None:
        threshold = _new_threshold()
        await set_spawn_threshold(chat_id, threshold)

    if count >= threshold:
        active = await get_active_spawn(chat_id)
        if not active:
            await reset_message_count(chat_id)
            new_threshold = _new_threshold()
            await set_spawn_threshold(chat_id, new_threshold)
            await _try_spawn(chat_id, context)


@maintenance_check
@error_handler
@registered_user
async def guess_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /guess <name> command."""
    user = update.effective_user
    chat = update.effective_chat
    message = update.effective_message

    if not user or not chat or chat.type == "private":
        await message.reply_text("Guessing only works in groups, bhai! 😄")
        return

    if not context.args:
        await message.reply_text("Usage: `/guess <character name>`", parse_mode="Markdown")
        return

    guess = " ".join(context.args).strip()

    # Cooldown check
    cd_key = f"guess_cd:{chat.id}:{user.id}"
    remaining = await check_cooldown(cd_key, 10)
    if remaining > 0:
        await message.reply_text(
            f"⏳ Hold on, bhai! Wait {remaining}s before your next guess. 🐸",
            quote=True,
        )
        return

    spawn = await get_active_spawn(chat.id)
    if not spawn:
        await message.reply_text("😅 No character is spawned right now! Wait for the next one.")
        return

    # Fuzzy matching
    from fuzzywuzzy import fuzz
    char_name = spawn["name"].lower()
    guess_lower = guess.lower()

    ratio = fuzz.partial_ratio(guess_lower, char_name)
    name_parts = char_name.split()
    part_match = any(part.startswith(guess_lower) or guess_lower.startswith(part) for part in name_parts)
    exact = guess_lower == char_name

    matched = exact or ratio >= 80 or part_match

    if not matched:
        await message.reply_text(
            "❌ Nope! That's not right. Keep trying! 🤔",
            quote=True,
        )
        return

    # Correct guess!
    await clear_active_spawn(chat.id)

    char_id = spawn["char_id"]
    rarity = spawn["rarity"]
    rarity_emoji = RARITY_TIERS[rarity]["emoji"]
    coin_value = RARITY_TIERS[rarity]["coin_value"]

    db = get_db()

    existing = (
        db.table("user_characters")
        .select("id")
        .eq("user_id", user.id)
        .eq("character_id", char_id)
        .execute()
    )

    premium = await is_premium(user.id)
    coin_multiplier = 2 if premium else 1

    if existing.data:
        # Duplicate → convert to coins
        coins_earned = coin_value * coin_multiplier
        await update_user_coins(user.id, coins_earned)
        await log_transaction(user.id, coins_earned, f"duplicate_char_{char_id}")

        owner_badge = " 👑" if user.id == OWNER_ID else ""
        await message.reply_text(
            f"🎴 {user.first_name}{owner_badge} caught *{spawn['name']}*!\n\n"
            f"{rarity_emoji} {rarity} — but you already own this one!\n"
            f"💰 Converted to *{coins_earned} coins* instead!",
            parse_mode="Markdown",
        )
    else:
        # Add to collection
        db.table("user_characters").insert({
            "user_id": user.id,
            "character_id": char_id,
            "level": 1,
            "affection": 0,
        }).execute()

        bonus = (coin_value // 5) * coin_multiplier
        if bonus > 0:
            await update_user_coins(user.id, bonus)
            await log_transaction(user.id, bonus, f"catch_char_{char_id}")

        await update_user_rank(user.id)

        wish = (
            db.table("wishlists")
            .select("id")
            .eq("user_id", user.id)
            .eq("character_id", char_id)
            .execute()
        )
        wish_text = "\n🌟 *This was on your wishlist!*" if wish.data else ""

        owner_badge = " 👑" if user.id == OWNER_ID else ""
        await message.reply_text(
            f"🎉 *{user.first_name}{owner_badge} caught {spawn['name']}!*\n\n"
            f"{rarity_emoji} {rarity}\n"
            f"📺 Series: {spawn.get('series', 'Unknown')}\n"
            f"💰 +{bonus} coins{wish_text}",
            parse_mode="Markdown",
        )

    # Update quest progress
    try:
        from bot.plugins.progression.quests import increment_quest_progress
        await increment_quest_progress(user.id, "guess")
    except Exception:
        pass

    # Bounty check
    try:
        from bot.plugins.gameplay.bounty import check_bounty_catch
        await check_bounty_catch(user.id, char_id, rarity, context)
    except Exception:
        pass


def get_handlers():
    return [
        MessageHandler(filters.TEXT & ~filters.COMMAND & filters.ChatType.GROUPS, message_counter),
        CommandHandler("guess", guess_command),
    ]
