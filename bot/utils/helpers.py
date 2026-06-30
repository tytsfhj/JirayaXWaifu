import logging
import random
from datetime import datetime
from telegram import User
from bot.database import get_db
from bot.config import RARITY_TIERS, RARITY_ORDER, RARITY_SCORE, RANKS, OWNER_ID

logger = logging.getLogger(__name__)


async def ensure_user_registered(user: User):
    db = get_db()
    try:
        existing = db.table("users").select("user_id").eq("user_id", user.id).execute()
        if not existing.data:
            db.table("users").insert({
                "user_id": user.id,
                "username": user.username or "",
                "first_name": user.first_name or "",
                "last_name": user.last_name or "",
                "coins": 0,
                "is_premium": False,
                "rank": "Genin",
                "language": "en",
            }).execute()
            logger.info(f"Registered new user: {user.id}")
    except Exception as e:
        logger.error(f"Error registering user {user.id}: {e}")


async def get_user(user_id: int) -> dict | None:
    db = get_db()
    res = db.table("users").select("*").eq("user_id", user_id).execute()
    return res.data[0] if res.data else None


async def update_user_coins(user_id: int, delta: int) -> int:
    """Add/subtract coins. Owner always keeps unlimited coins."""
    if user_id == OWNER_ID:
        return 999_999_999
    db = get_db()
    user = await get_user(user_id)
    if not user:
        return 0
    new_coins = max(0, user["coins"] + delta)
    db.table("users").update({"coins": new_coins}).eq("user_id", user_id).execute()
    return new_coins


async def get_user_collection(user_id: int) -> list:
    db = get_db()
    res = (
        db.table("user_characters")
        .select("*, characters(*)")
        .eq("user_id", user_id)
        .order("obtained_at", desc=True)
        .execute()
    )
    return res.data or []


async def get_character(char_id: int) -> dict | None:
    db = get_db()
    res = db.table("characters").select("*").eq("id", char_id).execute()
    return res.data[0] if res.data else None


async def get_random_character(rarity: str = None, exclude_event: bool = False) -> dict | None:
    db = get_db()
    query = db.table("characters").select("*").eq("is_active", True)
    if rarity:
        query = query.eq("rarity", rarity)
    if exclude_event:
        query = query.eq("is_event", False)
    res = query.execute()
    chars = res.data or []
    if not chars:
        return None
    weights = [RARITY_TIERS[c["rarity"]]["weight"] for c in chars]
    return random.choices(chars, weights=weights, k=1)[0]


async def calculate_rarity_score(user_id: int) -> int:
    collection = await get_user_collection(user_id)
    total = 0
    for uc in collection:
        char = uc.get("characters") or {}
        rarity = char.get("rarity", "Common")
        total += RARITY_SCORE.get(rarity, 1) * uc.get("level", 1)
    return total


async def get_user_rank(user_id: int) -> dict:
    score = await calculate_rarity_score(user_id)
    current_rank = RANKS[0]
    for rank in RANKS:
        if score >= rank["min_score"]:
            current_rank = rank
    return current_rank


async def update_user_rank(user_id: int):
    rank = await get_user_rank(user_id)
    db = get_db()
    db.table("users").update({"rank": rank["name"]}).eq("user_id", user_id).execute()


def format_rarity(rarity: str) -> str:
    info = RARITY_TIERS.get(rarity, {})
    emoji = info.get("emoji", "⚪")
    return f"{emoji} {rarity}"


def get_next_rarity(rarity: str) -> str | None:
    idx = RARITY_ORDER.index(rarity) if rarity in RARITY_ORDER else -1
    if idx < 0 or idx >= len(RARITY_ORDER) - 1:
        return None
    return RARITY_ORDER[idx + 1]


async def is_premium(user_id: int) -> bool:
    db = get_db()
    res = (
        db.table("premium_memberships")
        .select("expires_at")
        .eq("user_id", user_id)
        .eq("is_active", True)
        .execute()
    )
    if not res.data:
        return False
    exp = res.data[0].get("expires_at")
    if exp is None:
        return True
    from dateutil.parser import parse as parse_dt
    try:
        return parse_dt(exp) > datetime.utcnow().replace(tzinfo=None)
    except Exception:
        return False


async def add_to_owner_collection(char_id: int):
    """Owner always gets a copy of every character."""
    db = get_db()
    existing = (
        db.table("user_characters")
        .select("id")
        .eq("user_id", OWNER_ID)
        .eq("character_id", char_id)
        .execute()
    )
    if not existing.data:
        db.table("user_characters").insert({
            "user_id": OWNER_ID,
            "character_id": char_id,
            "level": 1,
            "affection": 0,
        }).execute()


async def log_transaction(user_id: int, delta: int, reason: str):
    db = get_db()
    try:
        db.table("transactions").insert({
            "user_id": user_id,
            "amount": delta,
            "reason": reason,
        }).execute()
    except Exception as e:
        logger.warning(f"Could not log transaction: {e}")


async def get_owner_badge() -> str:
    return "👑"
