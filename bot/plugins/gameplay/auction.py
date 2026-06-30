import logging
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler
from bot.database import get_db
from bot.config import AUCTION_DEFAULT_DURATION_HOURS, RARITY_TIERS
from bot.utils.helpers import get_user, update_user_coins, get_character, log_transaction
from bot.utils.decorators import maintenance_check, error_handler, registered_user

logger = logging.getLogger(__name__)


@maintenance_check
@error_handler
@registered_user
async def auction_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message
    args = context.args or []

    if not args:
        await message.reply_text(
            "Auction commands:\n"
            "`/auction list` — View active auctions\n"
            "`/auction start <char_id> <start_bid>` — List a character\n"
            "`/auction bid <auction_id> <amount>` — Place a bid",
            parse_mode="Markdown",
        )
        return

    action = args[0].lower()
    db = get_db()

    if action == "list":
        now = datetime.utcnow().isoformat()
        auctions = (
            db.table("auctions")
            .select("*, characters(*)")
            .eq("is_active", True)
            .gt("ends_at", now)
            .order("ends_at")
            .execute()
        )
        if not auctions.data:
            await message.reply_text("🏷️ No active auctions right now!")
            return

        lines = ["🏷️ *Active Auctions:*\n"]
        for a in auctions.data:
            char = a.get("characters") or {}
            rarity = char.get("rarity", "Common")
            emoji = RARITY_TIERS.get(rarity, {}).get("emoji", "⚪")
            ends = a["ends_at"][:16].replace("T", " ") + " UTC"
            lines.append(
                f"`#{a['id']}` {emoji} **{char.get('name', '?')}** ({rarity})\n"
                f"   Current bid: {a['current_bid']} coins | Ends: {ends}"
            )
        buttons = [[InlineKeyboardButton("🔄 Refresh", callback_data="auction:list")]]
        await message.reply_text(
            "\n".join(lines), parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(buttons),
        )

    elif action == "start":
        if len(args) < 3 or not args[1].isdigit() or not args[2].isdigit():
            await message.reply_text("Usage: `/auction start <char_id> <start_bid>`")
            return

        char_id = int(args[1])
        start_bid = int(args[2])

        if start_bid < 1:
            await message.reply_text("❌ Starting bid must be at least 1 coin.")
            return

        uc = db.table("user_characters").select("*").eq("user_id", user.id).eq("character_id", char_id).execute()
        if not uc.data:
            await message.reply_text("❌ You don't own that character.")
            return

        char = await get_character(char_id)
        ends_at = (datetime.utcnow() + timedelta(hours=AUCTION_DEFAULT_DURATION_HOURS)).isoformat()

        # Remove from collection (locked in auction)
        db.table("user_characters").update({"in_auction": True}).eq("id", uc.data[0]["id"]).execute()

        result = db.table("auctions").insert({
            "seller_id": user.id,
            "character_id": char_id,
            "start_bid": start_bid,
            "current_bid": start_bid,
            "highest_bidder_id": None,
            "is_active": True,
            "ends_at": ends_at,
            "created_at": datetime.utcnow().isoformat(),
        }).execute()

        auction_id = result.data[0]["id"] if result.data else "?"
        await message.reply_text(
            f"🏷️ *Auction Started!*\n\n"
            f"**{char['name'] if char else 'Character'}** is now up for auction!\n"
            f"Starting bid: {start_bid} coins\n"
            f"Ends in: {AUCTION_DEFAULT_DURATION_HOURS} hours\n"
            f"Auction ID: `#{auction_id}`",
            parse_mode="Markdown",
        )

    elif action == "bid":
        if len(args) < 3 or not args[1].isdigit() or not args[2].isdigit():
            await message.reply_text("Usage: `/auction bid <auction_id> <amount>`")
            return

        auction_id = int(args[1])
        amount = int(args[2])
        now = datetime.utcnow().isoformat()

        auction_res = (
            db.table("auctions").select("*").eq("id", auction_id).eq("is_active", True).gt("ends_at", now).execute()
        )
        if not auction_res.data:
            await message.reply_text("❌ Auction not found or has ended.")
            return

        auction = auction_res.data[0]

        if auction["seller_id"] == user.id:
            await message.reply_text("❌ You can't bid on your own auction!")
            return

        if amount <= auction["current_bid"]:
            await message.reply_text(f"❌ Bid must be higher than current bid ({auction['current_bid']} coins).")
            return

        user_data = await get_user(user.id)
        if not user_data or user_data["coins"] < amount:
            await message.reply_text(f"❌ Not enough coins! You have {user_data['coins'] if user_data else 0}.")
            return

        # Refund previous highest bidder
        prev_bidder = auction.get("highest_bidder_id")
        if prev_bidder and prev_bidder != user.id:
            await update_user_coins(prev_bidder, auction["current_bid"])
            try:
                await context.bot.send_message(
                    chat_id=prev_bidder,
                    text=f"💔 You've been outbid on auction #{auction_id}! Your {auction['current_bid']} coins have been refunded.",
                )
            except Exception:
                pass

        # Deduct coins and place bid
        await update_user_coins(user.id, -amount)
        await log_transaction(user.id, -amount, f"auction_bid_{auction_id}")

        db.table("auctions").update({
            "current_bid": amount,
            "highest_bidder_id": user.id,
        }).eq("id", auction_id).execute()

        char = await get_character(auction["character_id"])
        await message.reply_text(
            f"✅ *Bid placed!*\n\n"
            f"**{char['name'] if char else 'Character'}** — Auction #{auction_id}\n"
            f"Your bid: {amount} coins\n"
            f"You're now the highest bidder!",
            parse_mode="Markdown",
        )


async def settle_auctions_job(context):
    """Settle expired auctions."""
    db = get_db()
    now = datetime.utcnow().isoformat()
    expired = (
        db.table("auctions")
        .select("*")
        .eq("is_active", True)
        .lt("ends_at", now)
        .execute()
    )

    for auction in (expired.data or []):
        db.table("auctions").update({"is_active": False}).eq("id", auction["id"]).execute()

        char = await get_character(auction["character_id"])
        char_name = char["name"] if char else "Character"

        if auction.get("highest_bidder_id"):
            winner_id = auction["highest_bidder_id"]
            # Give char to winner
            uc = db.table("user_characters").select("id").eq("user_id", auction["seller_id"]).eq("character_id", auction["character_id"]).execute()
            if uc.data:
                db.table("user_characters").update({"user_id": winner_id, "in_auction": False}).eq("id", uc.data[0]["id"]).execute()

            # Pay seller
            await update_user_coins(auction["seller_id"], auction["current_bid"])
            await log_transaction(auction["seller_id"], auction["current_bid"], f"auction_sold_{auction['id']}")

            try:
                await context.bot.send_message(chat_id=winner_id, text=f"🏆 You won auction #{auction['id']}! **{char_name}** is now yours!", parse_mode="Markdown")
                await context.bot.send_message(chat_id=auction["seller_id"], text=f"💰 Your auction ended! **{char_name}** sold for {auction['current_bid']} coins!", parse_mode="Markdown")
            except Exception:
                pass
        else:
            # No bids — return to seller
            db.table("user_characters").update({"in_auction": False}).eq("user_id", auction["seller_id"]).eq("character_id", auction["character_id"]).execute()
            try:
                await context.bot.send_message(chat_id=auction["seller_id"], text=f"😢 Your auction for **{char_name}** ended with no bids. Character returned.", parse_mode="Markdown")
            except Exception:
                pass


@error_handler
async def auction_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data == "auction:list":
        db = get_db()
        now = datetime.utcnow().isoformat()
        auctions = db.table("auctions").select("*, characters(*)").eq("is_active", True).gt("ends_at", now).execute()
        if not auctions.data:
            await query.edit_message_text("🏷️ No active auctions right now!")
            return
        lines = ["🏷️ *Active Auctions:*\n"]
        for a in auctions.data:
            char = a.get("characters") or {}
            rarity = char.get("rarity", "Common")
            emoji = RARITY_TIERS.get(rarity, {}).get("emoji", "⚪")
            lines.append(f"`#{a['id']}` {emoji} **{char.get('name', '?')}** — {a['current_bid']} coins")
        await query.edit_message_text("\n".join(lines), parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔄 Refresh", callback_data="auction:list")]]))


def get_handlers():
    return [
        CommandHandler("auction", auction_command),
        CallbackQueryHandler(auction_callback, pattern=r"^auction:list$"),
    ]
