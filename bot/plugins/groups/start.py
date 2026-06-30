import logging
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler
from bot.config import OWNER_ID, SUPPORT_CHAT
from bot.utils.helpers import ensure_user_registered
from bot.utils.inline.start import (
    start_pm_keyboard, start_group_keyboard, back_to_menu_keyboard,
)
from bot.utils.inline.help import (
    help_categories_keyboard, help_section_keyboard, HELP_TEXTS,
)
from bot.utils.decorators import error_handler

logger = logging.getLogger(__name__)

MENU_TEXTS = {
    "characters": (
        "🎴 *Characters*\n\n"
        "Collect anime waifus and husbandos from 6 rarity tiers!\n\n"
        "**Rarities:** ⚪ Common → 🟢 Uncommon → 🔵 Rare → 🟣 Epic → 🟡 Legendary → 🔴 Mythic\n\n"
        "**Key Commands:**\n"
        "• `/guess <name>` — Catch spawned characters in groups\n"
        "• `/harem` — View your collection\n"
        "• `/char <id>` — View character details\n"
        "• `/fuse <id1> <id2> <id3>` — Fuse 3 same-rarity chars into higher rarity\n"
        "• `/levelup <id>` — Level up a character (costs coins)\n"
        "• `/wish add/remove/list` — Manage wishlist"
    ),
    "gameplay": (
        "🎮 *Gameplay*\n\n"
        "Challenge others, trade, and compete!\n\n"
        "• `/duel @user` — Challenge to a rarity-weighted duel\n"
        "• `/trade @user <your_id> <their_id>` — Propose a character trade\n"
        "• `/auction` — Browse and participate in auctions\n"
        "• `/bounty` — View active bounties for bonus coins\n"
        "• `/quest` — Daily quests for coin rewards\n"
        "• `/referral` — Get your invite link (earn bonus coins)"
    ),
    "economy": (
        "💰 *Economy*\n\n"
        "Earn and spend coins throughout the game!\n\n"
        "• `/daily` — Daily coin reward with streak bonus\n"
        "• `/streak` — Check your daily streak\n"
        "• `/shop` — Buy power-ups and items\n"
        "• `/gacha` — Random character pull with pity system\n"
        "• `/gift @user <coins|char:id>` — Gift coins or characters\n"
        "• `/requestpremium` — Request premium membership"
    ),
    "progression": (
        "🏆 *Progression*\n\n"
        "Ranks: Genin → Chunin → Jonin → Kage → Hokage\n\n"
        "• `/profile` — View your full stats & rank\n"
        "• `/leaderboard` — Global & group rankings\n"
        "• `/achievements` — Your badge collection\n"
        "• `/prestige` — Reset for a permanent prestige badge\n"
        "• `/whatsnew` — Latest bot updates"
    ),
    "chatbot": (
        "🤖 *Jiraya AI Chatbot*\n\n"
        "Talk to the legendary Sannin himself!\n\n"
        "**Trigger Jiraya by:**\n"
        "• Mentioning: jiraya, master, sensei\n"
        "• Replying to his messages\n\n"
        "**Commands:**\n"
        "• `/prophecy` — Random Jiraya prophecy\n"
        "• `/notebook` — Jiraya reports your stats humorously\n"
        "• `/language` — Set your preferred language\n"
        "• `/jiraya on|off` — Toggle in group (group owner)\n"
        "• `/setmode normal|sage|story|pervy` — Change mode (group owner)"
    ),
    "owner": (
        "👑 *Owner Panel*\n\n"
        "• `/givecoin @user <amount>` — Grant coins\n"
        "• `/givechar @user <id>` — Grant a character (copied, not moved)\n"
        "• `/addpremium @user <duration>` — Grant premium (2h/7d/3m)\n"
        "• `/revokepremium @user` — Remove premium\n"
        "• `/addsudo @user` / `/removesudo @user`\n"
        "• `/ban @user` / `/unban @user`\n"
        "• `/broadcast <message>` — Message all users\n"
        "• `/uploadchar` — Manual character upload\n"
        "• `/maintenance on|off` — Toggle maintenance mode\n"
        "• `/setbounty <char_id> <prize>` — Manual bounty\n"
        "• `/addshopitem` / `/removeshopitem` — Manage shop"
    ),
    "help": None,
}

START_TEXT_PM = (
    "🐸 *Welcome to Jiraya X Waifu!*\n\n"
    "I am the Gallant Jiraiya — legendary Sannin, master researcher, "
    "and your guide to the greatest waifu collection game!\n\n"
    "🎴 Catch characters in groups by guessing their names\n"
    "⚔️ Duel others, trade, and climb the leaderboard\n"
    "🤖 Chat with me anytime — just say *jiraya* or *sensei*!\n\n"
    "Choose a category below to explore:"
)

START_TEXT_GROUP = (
    "🐸 *Jiraya X Waifu is here!*\n\n"
    "I'll spawn anime characters in this group — guess their name with `/guess <name>` to catch them!\n\n"
    "💰 Earn coins, build your collection, duel others!\n"
    "📬 Open in PM for the full experience:"
)


@error_handler
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    chat = update.effective_chat
    await ensure_user_registered(user)

    # Handle referral deep link
    if context.args:
        arg = context.args[0]
        if arg.startswith("ref_"):
            try:
                referrer_id = int(arg[4:])
                from bot.plugins.gameplay.referral import process_referral
                await process_referral(user.id, referrer_id, context)
            except Exception:
                pass

    if chat.type == "private":
        bot = await context.bot.get_me()
        await update.effective_message.reply_text(
            START_TEXT_PM,
            parse_mode="Markdown",
            reply_markup=start_pm_keyboard(user.id),
        )
    else:
        bot = await context.bot.get_me()
        await update.effective_message.reply_text(
            START_TEXT_GROUP,
            parse_mode="Markdown",
            reply_markup=start_group_keyboard(bot.username),
        )


@error_handler
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if chat.type == "private":
        await update.effective_message.reply_text(
            "❓ *Help Menu*\n\nChoose a category to learn more:",
            parse_mode="Markdown",
            reply_markup=help_categories_keyboard(),
        )
    else:
        bot = await context.bot.get_me()
        from telegram import InlineKeyboardButton, InlineKeyboardMarkup
        await update.effective_message.reply_text(
            "❓ Need help? Open the bot in PM for the full help menu!",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📬 Open Help in PM", url=f"https://t.me/{bot.username}?start=help")]
            ]),
        )


@error_handler
async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user = query.from_user
    await query.answer()

    action = query.data.replace("menu:", "")

    if action == "close":
        await query.message.delete()
        return

    if action == "main":
        await query.edit_message_text(
            START_TEXT_PM,
            parse_mode="Markdown",
            reply_markup=start_pm_keyboard(user.id),
        )
        return

    if action == "help":
        await query.edit_message_text(
            "❓ *Help Menu*\n\nChoose a category:",
            parse_mode="Markdown",
            reply_markup=help_categories_keyboard(),
        )
        return

    # Specific menu sections
    text = MENU_TEXTS.get(action)
    if text is None and action in MENU_TEXTS:
        # help section
        text = "❓ *Help Menu*"

    if text:
        if action == "owner" and user.id != OWNER_ID:
            await query.answer("🚫 Owner only!", show_alert=True)
            return
        await query.edit_message_text(
            text,
            parse_mode="Markdown",
            reply_markup=back_to_menu_keyboard(),
        )
    else:
        await query.answer("Section not found", show_alert=True)


@error_handler
async def help_section_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    section = query.data.replace("help:", "")
    text = HELP_TEXTS.get(section)
    if text:
        from bot.utils.inline.help import help_section_keyboard
        await query.edit_message_text(
            text,
            parse_mode="Markdown",
            reply_markup=help_section_keyboard(section),
        )
    else:
        await query.answer("Section not found", show_alert=True)


def get_handlers():
    return [
        CommandHandler("start", start_command),
        CommandHandler("help", help_command),
        CallbackQueryHandler(menu_callback, pattern=r"^menu:"),
        CallbackQueryHandler(help_section_callback, pattern=r"^help:"),
    ]
