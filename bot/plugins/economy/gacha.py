import logging
import random
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from bot.database import get_db
from bot.config import RARITY_TIERS, RARITY_ORDER, GACHA_PITY_LIMIT, OWNER_ID
from bot.utils.helpers import (
    get_user, update_user_coins, get_random_character,
    add_to_owner_collection, log_transaction, is_premium, update_user_rank,
)
from bot.utils.decorators import maintenance_check, error_handler, registered_user

logger = logging.getLogger(__name__)

GACHA_COST = 150
GACHA_ODDS = {
    "Common": 40, "Uncommon": 28, "Rare": 18,
    "Epic": 8, "Legendary": 5, "Mythic": 1,
}


def _weighted_rarity() -> str:
    rarities = list(GACHA_ODDS.keys())
    weights = list(GACHA_ODDS.values())
    return random.choices(rarities, weights=weights, k=1)[0]


async def _get_pity(user_id: int) -> int:
    db = get_db()
    res = db.table("gacha_pity").select("pulls_since_legendary").eq("user_id", user_id).execute()
    return res.data[0]["pulls_since_legendary"] if res.data else 0


async def _update_pity(user_id: int, reset: bool):
    db = get_db()
    existing = db.table("gacha_pity").select("id").eq("user_id", user_id).execute()
    if reset:
        val = 0
    else:
        current = await _get_pity(user_id)
        val = current + 1

    if existing.data:
        db.table("gacha_pity").update({"pulls_since_legendary": val}).eq("user_id", user_id).execute()
    else:
        db.table("gacha_pity").insert({"user_id": user_id, "pulls_since_legendary": val}).execute()


@maintenance_check
@error_handler
@registered_user
async def gacha_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db = get_db()

    user_data = await get_user(user.id)
    if not user_data:
        return

    # Check for extra gacha pull item
    pull_item = db.table("user_items").select("*").eq("user_id", user.id).eq("item_type", "gacha_pull").gt("quantity", 0).execute()
    free_pull = bool(pull_item.data)

    premium = await is_premium(user.id)
    cost = GACHA_COST if not premium else GACHA_COST // 2

    if not free_pull:
        if user.id != OWNER_ID and user_data["coins"] < cost:
            await update.effective_message.reply_text(
                f"❌ Not enough coins! Gacha costs {cost} coins.\n"
                f"You have: {user_data['coins']} coins.\n"
                f"Earn more with /daily, guessing, and duels!"
            )
            return
        await update_user_coins(user.id, -cost)
        await log_transaction(user.id, -cost, "gacha_pull")
    else:
        # Consume one pull item
        new_qty = pull_item.data[0]["quantity"] - 1
        if new_qty <= 0:
            db.table("user_items").delete().eq("id", pull_item.data[0]["id"]).execute()
        else:
            db.table("user_items").update({"quantity": new_qty}).eq("id", pull_item.data[0]["id"]).execute()

    # Pity system
    pity = await _get_pity(user.id)
    if pity >= GACHA_PITY_LIMIT:
        rarity = random.choice(["Legendary", "Mythic"])
        await _update_pity(user.id, reset=True)
    else:
        # Check for rarity boost
        rarity_boost = db.table("user_items").select("*").eq("user_id", user.id).eq("item_type", "rarity_boost").gt("quantity", 0).execute()
        if rarity_boost.data:
            # Guaranteed Rare+
            rarity = random.choices(
                ["Rare", "Epic", "Legendary", "Mythic"],
                weights=[50, 30, 15, 5], k=1
            )[0]
            new_qty = rarity_boost.data[0]["quantity"] - 1
            if new_qty <= 0:
                db.table("user_items").delete().eq("id", rarity_boost.data[0]["id"]).execute()
            else:
                db.table("user_items").update({"quantity": new_qty}).eq("id", rarity_boost.data[0]["id"]).execute()
        else:
            rarity = _weighted_rarity()

        is_legendary_plus = rarity in ("Legendary", "Mythic")
        await _update_pity(user.id, reset=is_legendary_plus)

    char = await get_random_character(rarity=rarity)
    if not char:
        from bot.plugins.characters.ai_gen import generate_character
        char = await generate_character(rarity=rarity)

    if not char:
        await update_user_coins(user.id, cost)
        await update.effective_message.reply_text("⚠️ Gacha failed — no characters available. Coins refunded.")
        return

    # Check duplicate
    existing = db.table("user_characters").select("id").eq("user_id", user.id).eq("character_id", char["id"]).execute()
    coin_value = RARITY_TIERS[rarity]["coin_value"]

    if existing.data:
        coins_back = coin_value // 2
        await update_user_coins(user.id, coins_back)
        await log_transaction(user.id, coins_back, f"gacha_dup_{char['id']}")
        result_text = f"Already owned! Converted to {coins_back} coins."
    else:
        db.table("user_characters").insert({
            "user_id": user.id,
            "character_id": char["id"],
            "level": 1,
            "affection": 0,
        }).execute()
        await update_user_rank(user.id)
        result_text = f"Added to your collection!"

    rarity_emoji = RARITY_TIERS[rarity]["emoji"]
    free_text = " *(Free Pull!)*" if free_pull else f" ({cost} coins)"
    pity_text = f"\n🎯 Pity: {min(pity+1, GACHA_PITY_LIMIT)}/{GACHA_PITY_LIMIT}" if not free_pull else ""

    caption = (
        f"🎰 *Gacha Pull!*{free_text}\n\n"
        f"{rarity_emoji} **{rarity}** — {char['name']}\n"
        f"📺 {char.get('series', 'Unknown')}\n\n"
        f"{result_text}{pity_text}"
    )

    if char.get("image_url"):
        await update.effective_message.reply_photo(
            photo=char["image_url"], caption=caption, parse_mode="Markdown"
        )
    else:
        await update.effective_message.reply_text(caption, parse_mode="Markdown")


def get_handlers():
    return [CommandHandler("gacha", gacha_command)]
