import logging
import random
from datetime import datetime, timedelta
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from bot.database import get_db
from bot.config import RARITY_ORDER, RARITY_TIERS
from bot.utils.helpers import update_user_coins, log_transaction
from bot.utils.decorators import maintenance_check, error_handler, registered_user, sudo_or_owner

logger = logging.getLogger(__name__)

BOUNTY_PRIZES = {
    "daily":   {"min": 200,  "max": 500},
    "weekly":  {"min": 500,  "max": 2000},
    "monthly": {"min": 2000, "max": 10000},
}


async def generate_bounty(bounty_type: str) -> dict:
    db = get_db()
    rarity = random.choices(
        RARITY_ORDER,
        weights=[10, 15, 25, 25, 15, 10],
        k=1,
    )[0]
    res = db.table("characters").select("*").eq("rarity", rarity).eq("is_active", True).execute()
    chars = res.data or []
    if not chars:
        chars = db.table("characters").select("*").eq("is_active", True).execute().data or []

    if not chars:
        return {}

    char = random.choice(chars)
    prizes = BOUNTY_PRIZES[bounty_type]
    prize = random.randint(prizes["min"], prizes["max"])
    now = datetime.utcnow()

    if bounty_type == "daily":
        expires = now + timedelta(days=1)
    elif bounty_type == "weekly":
        expires = now + timedelta(weeks=1)
    else:
        expires = now + timedelta(days=30)

    data = {
        "bounty_type": bounty_type,
        "target_char_id": char["id"],
        "target_rarity": rarity,
        "prize_coins": prize,
        "is_active": True,
        "expires_at": expires.isoformat(),
        "created_at": now.isoformat(),
    }
    result = db.table("bounties").insert(data).execute()
    if result.data:
        return {**result.data[0], "character": char}
    return {}


async def check_bounty_catch(user_id: int, char_id: int, rarity: str, context):
    """Check if the caught character satisfies any active bounty."""
    db = get_db()
    now = datetime.utcnow().isoformat()

    # Check specific char bounty
    char_bounty = (
        db.table("bounties")
        .select("*")
        .eq("target_char_id", char_id)
        .eq("is_active", True)
        .gt("expires_at", now)
        .execute()
    )

    # Check rarity bounty
    rarity_bounty = (
        db.table("bounties")
        .select("*")
        .eq("target_rarity", rarity)
        .eq("is_active", True)
        .is_("target_char_id", "null")
        .gt("expires_at", now)
        .execute()
    )

    matched = (char_bounty.data or []) + (rarity_bounty.data or [])

    for bounty in matched:
        prize = bounty["prize_coins"]
        await update_user_coins(user_id, prize)
        await log_transaction(user_id, prize, f"bounty_{bounty['id']}")
        db.table("bounties").update({"is_active": False, "claimed_by": user_id}).eq("id", bounty["id"]).execute()

        try:
            await context.bot.send_message(
                chat_id=user_id,
                text=f"🎯 *Bounty Claimed!*\n\nYou completed a {bounty['bounty_type']} bounty!\n💰 +{prize} coins!",
                parse_mode="Markdown",
            )
        except Exception:
            pass


async def post_bounty_jobs(context):
    """Generate and announce bounties to all active groups."""
    now = datetime.utcnow()
    db = get_db()

    tasks = []

    # Daily bounty
    existing_daily = db.table("bounties").select("id").eq("bounty_type", "daily").eq("is_active", True).execute()
    if not existing_daily.data:
        tasks.append("daily")

    # Weekly bounty (Monday)
    if now.weekday() == 0:
        existing_weekly = db.table("bounties").select("id").eq("bounty_type", "weekly").eq("is_active", True).execute()
        if not existing_weekly.data:
            tasks.append("weekly")

    # Monthly bounty (1st of month)
    if now.day == 1:
        existing_monthly = db.table("bounties").select("id").eq("bounty_type", "monthly").eq("is_active", True).execute()
        if not existing_monthly.data:
            tasks.append("monthly")

    for bounty_type in tasks:
        bounty = await generate_bounty(bounty_type)
        if not bounty:
            continue

        char = bounty.get("character", {})
        rarity = bounty.get("target_rarity", "Unknown")
        emoji = RARITY_TIERS.get(rarity, {}).get("emoji", "⚪")
        prize = bounty.get("prize_coins", 0)

        announcement = (
            f"🎯 *New {bounty_type.title()} Bounty!*\n\n"
            f"Target: {emoji} **{char.get('name', 'Unknown')}** ({rarity})\n"
            f"Series: {char.get('series', 'Unknown')}\n"
            f"Prize: 💰 {prize} coins\n\n"
            f"Catch this character to claim the bounty!"
        )

        groups = db.table("groups").select("chat_id").eq("is_active", True).execute()
        for group in (groups.data or []):
            try:
                await context.bot.send_message(
                    chat_id=group["chat_id"],
                    text=announcement,
                    parse_mode="Markdown",
                )
            except Exception as e:
                logger.warning(f"Could not send bounty to {group['chat_id']}: {e}")


@maintenance_check
@error_handler
@registered_user
async def bounty_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = get_db()
    now = datetime.utcnow().isoformat()
    bounties = (
        db.table("bounties")
        .select("*, characters!bounties_target_char_id_fkey(*)")
        .eq("is_active", True)
        .gt("expires_at", now)
        .execute()
    )

    if not bounties.data:
        await update.effective_message.reply_text("🎯 No active bounties right now. Check back soon!")
        return

    lines = ["🎯 *Active Bounties:*\n"]
    for b in bounties.data:
        char = b.get("characters") or {}
        rarity = b.get("target_rarity", "?")
        emoji = RARITY_TIERS.get(rarity, {}).get("emoji", "⚪")
        lines.append(
            f"**{b['bounty_type'].title()}**: {emoji} {char.get('name', 'Any ' + rarity)} — "
            f"💰 {b['prize_coins']} coins"
        )

    await update.effective_message.reply_text("\n".join(lines), parse_mode="Markdown")


def get_handlers():
    return [CommandHandler("bounty", bounty_command)]
