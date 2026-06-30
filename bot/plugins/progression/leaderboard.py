import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler
from bot.database import get_db
from bot.utils.decorators import maintenance_check, error_handler, registered_user

logger = logging.getLogger(__name__)


@maintenance_check
@error_handler
@registered_user
async def leaderboard_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    is_group = chat and chat.type != "private"

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🌍 Global", callback_data="lb:global:coins"),
            InlineKeyboardButton("📍 This Group", callback_data=f"lb:group:{chat.id}:coins") if is_group else InlineKeyboardButton("📊 Collection", callback_data="lb:global:collection"),
        ],
        [
            InlineKeyboardButton("💰 By Coins", callback_data="lb:global:coins"),
            InlineKeyboardButton("🎴 By Collection", callback_data="lb:global:collection"),
        ],
    ])

    await update.effective_message.reply_text(
        "🏆 *Leaderboards*\nChoose a category:",
        parse_mode="Markdown",
        reply_markup=keyboard,
    )


@error_handler
async def leaderboard_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.split(":")

    scope = parts[1]  # global or group
    metric = parts[-1]  # coins or collection

    db = get_db()

    if scope == "global":
        if metric == "coins":
            res = db.table("users").select("user_id, first_name, coins").order("coins", desc=True).limit(10).execute()
            title = "🌍 Global Leaderboard — Top Coins"
            lines = [f"#{i+1} **{u['first_name']}** — 💰 {u['coins']}" for i, u in enumerate(res.data or [])]
        else:
            res = (
                db.table("user_characters")
                .select("user_id", count="exact")
                .execute()
            )
            counts = {}
            for uc in (res.data or []):
                uid = uc["user_id"]
                counts[uid] = counts.get(uid, 0) + 1
            sorted_counts = sorted(counts.items(), key=lambda x: x[1], reverse=True)[:10]

            title = "🌍 Global Leaderboard — Top Collections"
            lines = []
            for i, (uid, cnt) in enumerate(sorted_counts):
                user_res = db.table("users").select("first_name").eq("user_id", uid).execute()
                name = user_res.data[0]["first_name"] if user_res.data else str(uid)
                lines.append(f"#{i+1} **{name}** — 🎴 {cnt} characters")

    elif scope == "group":
        chat_id = int(parts[2])
        # Group leaderboard based on guess count in this group
        res = (
            db.table("group_stats")
            .select("user_id, guess_count")
            .eq("chat_id", chat_id)
            .order("guess_count", desc=True)
            .limit(10)
            .execute()
        )
        title = "📍 Group Leaderboard — Top Catchers"
        lines = []
        for i, gs in enumerate(res.data or []):
            user_res = db.table("users").select("first_name").eq("user_id", gs["user_id"]).execute()
            name = user_res.data[0]["first_name"] if user_res.data else str(gs["user_id"])
            lines.append(f"#{i+1} **{name}** — 🎴 {gs['guess_count']} catches")

    if not lines:
        text = f"{title}\n\nNo data yet!"
    else:
        text = f"{title}\n\n" + "\n".join(lines)

    buttons = [[
        InlineKeyboardButton("🌍 Global Coins", callback_data="lb:global:coins"),
        InlineKeyboardButton("🌍 Global Collection", callback_data="lb:global:collection"),
    ]]
    await query.edit_message_text(text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(buttons))


def get_handlers():
    return [
        CommandHandler("leaderboard", leaderboard_command),
        CallbackQueryHandler(leaderboard_callback, pattern=r"^lb:"),
    ]
