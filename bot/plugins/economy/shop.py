import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler
from bot.database import get_db
from bot.utils.helpers import get_user, update_user_coins, log_transaction
from bot.utils.decorators import maintenance_check, error_handler, registered_user, owner_only

logger = logging.getLogger(__name__)

DEFAULT_SHOP_ITEMS = [
    {"name": "Re-roll Spawn",      "description": "Force a new character spawn in this group",  "price": 50,  "item_type": "reroll",        "value": "1"},
    {"name": "Streak Shield",      "description": "Protects your daily streak once",            "price": 100, "item_type": "streak_shield",  "value": "1"},
    {"name": "Guess Boost",        "description": "Earn 2x coins for the next 10 guesses",     "price": 200, "item_type": "guess_boost",    "value": "10"},
    {"name": "Rarity Boost",       "description": "Next spawn guaranteed Rare+",               "price": 500, "item_type": "rarity_boost",   "value": "1"},
    {"name": "Extra Gacha Pull",   "description": "One extra gacha pull",                       "price": 300, "item_type": "gacha_pull",     "value": "1"},
    {"name": "XP Boost",           "description": "2x leveling speed for 24 hours",            "price": 150, "item_type": "xp_boost",       "value": "24"},
]


async def seed_shop_items():
    db = get_db()
    existing = db.table("shop_items").select("id").execute()
    if not existing.data:
        db.table("shop_items").insert(DEFAULT_SHOP_ITEMS).execute()
        logger.info("Seeded default shop items")


@maintenance_check
@error_handler
@registered_user
async def shop_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = get_db()
    items = db.table("shop_items").select("*").eq("is_active", True).order("price").execute()

    if not items.data:
        await update.effective_message.reply_text("🏪 The shop is currently empty!")
        return

    user = update.effective_user
    user_data = await get_user(user.id)
    coins = user_data["coins"] if user_data else 0

    lines = [f"🏪 *Jiraya's Item Shop*\nYour coins: 💰 {coins}\n"]
    buttons = []
    for item in items.data:
        affordable = "✅" if coins >= item["price"] else "❌"
        lines.append(f"{affordable} **{item['name']}** — {item['price']} coins\n_{item['description']}_\n")
        buttons.append([InlineKeyboardButton(
            f"Buy: {item['name']} ({item['price']}💰)",
            callback_data=f"shop:buy:{item['id']}",
        )])

    await update.effective_message.reply_text(
        "\n".join(lines),
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(buttons),
    )


@error_handler
async def shop_buy_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user = query.from_user
    item_id = int(query.data.split(":")[2])

    db = get_db()
    item_res = db.table("shop_items").select("*").eq("id", item_id).eq("is_active", True).execute()
    if not item_res.data:
        await query.answer("Item not found!", show_alert=True)
        return

    item = item_res.data[0]
    user_data = await get_user(user.id)
    if not user_data:
        return

    if user_data["coins"] < item["price"]:
        await query.answer(f"❌ Not enough coins! Need {item['price']}, you have {user_data['coins']}.", show_alert=True)
        return

    await update_user_coins(user.id, -item["price"])
    await log_transaction(user.id, -item["price"], f"shop_buy_{item['item_type']}")

    # Apply item effect
    item_type = item["item_type"]
    value = item.get("value", "1")

    existing = db.table("user_items").select("*").eq("user_id", user.id).eq("item_type", item_type).execute()
    if existing.data:
        new_qty = existing.data[0]["quantity"] + int(value)
        db.table("user_items").update({"quantity": new_qty}).eq("id", existing.data[0]["id"]).execute()
    else:
        db.table("user_items").insert({
            "user_id": user.id,
            "item_type": item_type,
            "quantity": int(value),
            "item_name": item["name"],
        }).execute()

    await query.edit_message_text(
        f"✅ *Purchase successful!*\n\n"
        f"You bought: **{item['name']}**\n"
        f"Cost: {item['price']} coins\n\n"
        f"_{item['description']}_",
        parse_mode="Markdown",
    )


@owner_only
@error_handler
async def addshopitem_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Add a shop item: /addshopitem <name>|<description>|<price>|<type>|<value>"""
    if not context.args:
        await update.effective_message.reply_text(
            "Usage: `/addshopitem Name|Description|Price|type|value`\n"
            "Example: `/addshopitem Lucky Charm|+10% coin bonus on next catch|75|lucky_charm|1`",
            parse_mode="Markdown",
        )
        return

    parts = " ".join(context.args).split("|")
    if len(parts) < 5:
        await update.effective_message.reply_text("❌ Need exactly 5 fields separated by |")
        return

    name, desc, price_str, itype, value = [p.strip() for p in parts[:5]]
    if not price_str.isdigit():
        await update.effective_message.reply_text("❌ Price must be a number.")
        return

    db = get_db()
    db.table("shop_items").insert({
        "name": name,
        "description": desc,
        "price": int(price_str),
        "item_type": itype,
        "value": value,
        "is_active": True,
    }).execute()

    await update.effective_message.reply_text(
        f"✅ Shop item added!\n**{name}** — {price_str} coins"
    )


@owner_only
@error_handler
async def removeshopitem_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("Usage: `/removeshopitem <item_id>`")
        return
    db = get_db()
    db.table("shop_items").update({"is_active": False}).eq("id", int(context.args[0])).execute()
    await update.effective_message.reply_text("✅ Shop item removed.")


def get_handlers():
    return [
        CommandHandler("shop", shop_command),
        CommandHandler("addshopitem", addshopitem_command),
        CommandHandler("removeshopitem", removeshopitem_command),
        CallbackQueryHandler(shop_buy_callback, pattern=r"^shop:buy:\d+$"),
    ]
