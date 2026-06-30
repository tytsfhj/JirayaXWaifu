from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from bot.config import OWNER_ID, SUPPORT_CHAT


def start_pm_keyboard(user_id: int) -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton("🎴 Characters", callback_data="menu:characters"),
            InlineKeyboardButton("🎮 Gameplay",   callback_data="menu:gameplay"),
            InlineKeyboardButton("💰 Economy",    callback_data="menu:economy"),
        ],
        [
            InlineKeyboardButton("🏆 Progression", callback_data="menu:progression"),
            InlineKeyboardButton("🤖 Jiraya AI",   callback_data="menu:chatbot"),
            InlineKeyboardButton("❓ Help",         callback_data="menu:help"),
        ],
        [
            InlineKeyboardButton("📢 Support", url=f"https://t.me/{SUPPORT_CHAT.lstrip('@')}"),
            InlineKeyboardButton("❌ Close",   callback_data="menu:close"),
        ],
    ]
    if user_id == OWNER_ID:
        buttons.insert(2, [InlineKeyboardButton("👑 Owner Panel", callback_data="menu:owner")])
    return InlineKeyboardMarkup(buttons)


def start_group_keyboard(bot_username: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📬 Open in PM", url=f"https://t.me/{bot_username}?start=menu")],
        [InlineKeyboardButton("📢 Support", url=f"https://t.me/{SUPPORT_CHAT.lstrip('@')}")],
    ])


def back_to_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🔙 Back", callback_data="menu:main"),
            InlineKeyboardButton("❌ Close", callback_data="menu:close"),
        ]
    ])
