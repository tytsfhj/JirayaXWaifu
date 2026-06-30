import logging
import random
import google.generativeai as genai
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler, MessageHandler, filters
from bot.config import (
    GEMINI_API_KEY, GEMINI_MODEL_PRIMARY, GEMINI_MODEL_FALLBACK,
    CHATBOT_TRIGGER_KEYWORDS, CHATBOT_MODES, GEMINI_DAILY_LIMIT_PER_USER,
)
from bot.cache import (
    get_conversation_memory, update_conversation_memory,
    get_chat_mood, set_chat_mood,
    get_gemini_usage, increment_gemini_usage,
    redis_get, redis_set,
)
from bot.database import get_db
from bot.utils.decorators import error_handler, registered_user
from bot.utils.helpers import get_user

logger = logging.getLogger(__name__)
genai.configure(api_key=GEMINI_API_KEY)


async def _get_chat_mode(chat_id: int) -> str:
    val = await redis_get(f"jiraya_mode:{chat_id}")
    return val if val in CHATBOT_MODES else "normal"


async def _is_jiraya_enabled(chat_id: int) -> bool:
    val = await redis_get(f"jiraya_enabled:{chat_id}")
    return val != "0"  # Default ON


async def _generate_response(user_id: int, chat_id: int, text: str, mode: str) -> str | None:
    usage = await get_gemini_usage(user_id)
    if usage >= GEMINI_DAILY_LIMIT_PER_USER:
        return "Arre bhai, aaj ka quota khatam ho gaya! 🐸 Jiraya's sensei duties are done for the day. Come back tomorrow, dattebayo!"

    await increment_gemini_usage(user_id)

    history = await get_conversation_memory(user_id, chat_id)
    mood = await get_chat_mood(chat_id)

    system_prompt = CHATBOT_MODES[mode]
    if mood == "happy":
        system_prompt += "\nThe conversation has been joyful and energetic — match that energy!"
    elif mood == "serious":
        system_prompt += "\nThe mood is thoughtful and sincere — be measured and genuine."
    elif mood == "annoyed":
        system_prompt += "\nThere's some tension in the air — Jiraya is slightly grumpy but still helpful."

    # Build conversation context
    context_lines = []
    for msg in history[-6:]:
        role = "User" if msg["role"] == "user" else "Jiraya"
        context_lines.append(f"{role}: {msg['text']}")

    full_prompt = (
        f"{system_prompt}\n\n"
        f"Previous conversation:\n" + "\n".join(context_lines) + "\n\n"
        f"User says: {text}\n\n"
        f"Jiraya responds:"
    ) if context_lines else (
        f"{system_prompt}\n\n"
        f"User says: {text}\n\n"
        f"Jiraya responds:"
    )

    try:
        model = genai.GenerativeModel(GEMINI_MODEL_PRIMARY)
        response = model.generate_content(full_prompt)
        reply = response.text.strip()
    except Exception as e:
        logger.warning(f"Primary Gemini model failed: {e}, trying fallback")
        try:
            model = genai.GenerativeModel(GEMINI_MODEL_FALLBACK)
            response = model.generate_content(full_prompt)
            reply = response.text.strip()
        except Exception as e2:
            logger.error(f"Gemini fallback also failed: {e2}")
            return "Aiyyo! Even this Sage hit a wall! 😅 Try again in a bit, bhai."

    await update_conversation_memory(user_id, chat_id, "user", text)
    await update_conversation_memory(user_id, chat_id, "jiraya", reply)

    # Detect mood from response
    mood_keywords = {
        "happy": ["haha", "😄", "😂", "amazing", "great", "wonderful"],
        "serious": ["wisdom", "pain", "loss", "truth", "believe"],
        "annoyed": ["ugh", "bhai", "seriously", "again?", "come on"],
    }
    for new_mood, keywords in mood_keywords.items():
        if any(kw in reply.lower() for kw in keywords):
            await set_chat_mood(chat_id, new_mood)
            break

    return reply


@error_handler
@registered_user
async def jiraya_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    chat = update.effective_chat

    if not message or not user or user.is_bot:
        return

    text = message.text or message.caption or ""
    if not text:
        return

    chat_id = chat.id
    is_group = chat.type != "private"

    # Check if Jiraya is enabled in this group
    if is_group and not await _is_jiraya_enabled(chat_id):
        return

    # Check triggers
    bot_id = context.bot.id
    is_reply_to_bot = (
        message.reply_to_message
        and message.reply_to_message.from_user
        and message.reply_to_message.from_user.id == bot_id
    )

    text_lower = text.lower()
    is_triggered = any(kw in text_lower for kw in CHATBOT_TRIGGER_KEYWORDS)

    if not (is_triggered or is_reply_to_bot or not is_group):
        return

    mode = await _get_chat_mode(chat_id)

    async with context.bot.action(chat_id, "typing"):
        reply = await _generate_response(user.id, chat_id, text, mode)

    if reply:
        await message.reply_text(reply, quote=True)


@error_handler
async def jiraya_toggle_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Group owner: /jiraya on|off"""
    from bot.utils.decorators import group_owner_only
    chat = update.effective_chat
    user = update.effective_user
    if not chat or chat.type == "private":
        await update.effective_message.reply_text("This command only works in groups.")
        return

    # Check if group owner
    from bot.config import OWNER_ID
    if user.id != OWNER_ID:
        try:
            member = await context.bot.get_chat_member(chat.id, user.id)
            if member.status not in ("creator",):
                await update.effective_message.reply_text("Only the group owner can toggle Jiraya!")
                return
        except Exception:
            return

    if not context.args:
        await update.effective_message.reply_text("Usage: `/jiraya on` or `/jiraya off`", parse_mode="Markdown")
        return

    state = context.args[0].lower()
    if state == "on":
        await redis_set(f"jiraya_enabled:{chat.id}", "1")
        await update.effective_message.reply_text("🐸 Jiraya is now ACTIVE in this group! Say his name to summon him~")
    elif state == "off":
        await redis_set(f"jiraya_enabled:{chat.id}", "0")
        await update.effective_message.reply_text("🤫 Jiraya has gone into hiding... He'll be back when called!")
    else:
        await update.effective_message.reply_text("Usage: `/jiraya on` or `/jiraya off`")


@error_handler
async def setmode_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Group owner: /setmode <normal|sage|story|pervy>"""
    chat = update.effective_chat
    user = update.effective_user
    if not chat or chat.type == "private":
        await update.effective_message.reply_text("This command only works in groups.")
        return

    from bot.config import OWNER_ID
    if user.id != OWNER_ID:
        try:
            member = await context.bot.get_chat_member(chat.id, user.id)
            if member.status not in ("creator",):
                await update.effective_message.reply_text("Only the group owner can change Jiraya's mode!")
                return
        except Exception:
            return

    if not context.args or context.args[0].lower() not in CHATBOT_MODES:
        modes_list = ", ".join(CHATBOT_MODES.keys())
        await update.effective_message.reply_text(f"Usage: `/setmode <{modes_list}>`", parse_mode="Markdown")
        return

    mode = context.args[0].lower()
    await redis_set(f"jiraya_mode:{chat.id}", mode)

    mode_desc = {
        "normal": "Casual Hinglish banter 🎯",
        "sage": "Wise Sage Mode 🧘 (serious life advice)",
        "story": "Story Mode 📖 (Naruto universe tales)",
        "pervy": "Pervy Sage Mode 😏 (comic relief)",
    }
    await update.effective_message.reply_text(
        f"🐸 Jiraya mode set to: **{mode.title()}**\n_{mode_desc[mode]}_",
        parse_mode="Markdown",
    )


@error_handler
@registered_user
async def prophecy_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    chat = update.effective_chat
    usage = await get_gemini_usage(user.id)

    if usage >= GEMINI_DAILY_LIMIT_PER_USER:
        await update.effective_message.reply_text(
            "🐸 The Great Toad Sage's visions are exhausted for today! Come back tomorrow."
        )
        return

    await increment_gemini_usage(user.id)

    try:
        model = genai.GenerativeModel(GEMINI_MODEL_PRIMARY)
        prompt = (
            "You are Jiraya from Naruto. Give one short (2-3 sentence) Naruto-flavored motivational prophecy "
            "or fortune in your voice. Make it poetic, wise, and slightly mysterious. "
            "Can be about strength, destiny, love, perseverance, or chakra. Hinglish is fine."
        )
        response = model.generate_content(prompt)
        prophecy = response.text.strip()
    except Exception as e:
        logger.error(f"Prophecy generation failed: {e}")
        prophecy = "The greatest battles aren't fought with jutsu, bhai — they're fought inside your own heart. Believe it! 🐸"

    await update.effective_message.reply_text(
        f"🔮 *The Great Toad Sage speaks...*\n\n_{prophecy}_",
        parse_mode="Markdown",
    )


@error_handler
@registered_user
async def notebook_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db = get_db()
    from bot.utils.helpers import get_user_collection

    user_data = await get_user(user.id)
    collection = await get_user_collection(user.id)
    duel_res = db.table("duel_stats").select("*").eq("user_id", user.id).execute()
    duel_data = duel_res.data[0] if duel_res.data else {"total_duels": 0, "wins": 0}

    try:
        model = genai.GenerativeModel(GEMINI_MODEL_PRIMARY)
        stats_summary = (
            f"coins: {user_data.get('coins', 0) if user_data else 0}, "
            f"characters: {len(collection)}, "
            f"duels: {duel_data['total_duels']}, wins: {duel_data['wins']}"
        )
        prompt = (
            f"You are Jiraya from Naruto. A user asked you to report their game stats. "
            f"Here are their stats: {stats_summary}. "
            f"Give a funny, in-character Jiraya commentary on these stats in Hinglish. "
            f"Be warm, funny, and slightly roast them. 3-4 sentences."
        )
        response = model.generate_content(prompt)
        commentary = response.text.strip()
    except Exception:
        commentary = f"Arre bhai, {user.first_name}! My research shows you've collected {len(collection)} waifus and won {duel_data['wins']} duels. Not bad for a student of mine! 📓"

    await update.effective_message.reply_text(
        f"📓 *Jiraya's Research Notes on {user.first_name}*\n\n_{commentary}_",
        parse_mode="Markdown",
    )


@error_handler
@registered_user
async def language_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not context.args:
        await update.effective_message.reply_text(
            "Set your preferred language:\n"
            "`/language en` — English\n"
            "`/language hi` — Hindi\n"
            "`/language hinglish` — Hinglish (default)",
            parse_mode="Markdown",
        )
        return

    lang = context.args[0].lower()
    valid = {"en": "English", "hi": "Hindi", "hinglish": "Hinglish"}
    if lang not in valid:
        await update.effective_message.reply_text("❌ Supported: en, hi, hinglish")
        return

    db = get_db()
    db.table("users").update({"language": lang}).eq("user_id", user.id).execute()
    await update.effective_message.reply_text(f"✅ Language set to **{valid[lang]}**!", parse_mode="Markdown")


async def inactivity_reminder_job(context):
    """DM users inactive for 3+ days with a Jiraya-style nudge."""
    from datetime import datetime, timedelta
    db = get_db()
    cutoff = (datetime.utcnow() - timedelta(days=3)).isoformat()

    inactive = (
        db.table("users")
        .select("user_id, first_name")
        .lt("last_seen", cutoff)
        .eq("opted_out_reminders", False)
        .execute()
    )

    for u in (inactive.data or []):
        try:
            await context.bot.send_message(
                chat_id=u["user_id"],
                text=(
                    f"🐸 Arre {u['first_name']} bhai! Jiraya here!\n\n"
                    "It's been 3 days since I've seen you in the game! "
                    "Your collection is getting lonely... come catch some waifus! 🎴\n\n"
                    "Use /daily to claim your reward!"
                ),
            )
        except Exception:
            pass


def get_handlers():
    return [
        CommandHandler("jiraya", jiraya_toggle_command),
        CommandHandler("setmode", setmode_command),
        CommandHandler("prophecy", prophecy_command),
        CommandHandler("notebook", notebook_command),
        CommandHandler("language", language_command),
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            jiraya_message_handler,
        ),
    ]
