import asyncio
import io
import json
import logging
import random
import re
import urllib.parse

import aiohttp
import google.generativeai as genai
from telegram import InputFile

from bot.config import (
    GEMINI_API_KEY, GEMINI_MODEL_PRIMARY, RARITY_ORDER, RARITY_TIERS,
    POLLINATIONS_WIDTH, POLLINATIONS_HEIGHT,
)
from bot.database import get_db
from bot.utils.helpers import add_to_owner_collection

logger = logging.getLogger(__name__)

genai.configure(api_key=GEMINI_API_KEY)

POLLINATIONS_BASE = "https://image.pollinations.ai/prompt/{prompt}"
POLLINATIONS_PARAMS = {
    "width": POLLINATIONS_WIDTH,
    "height": POLLINATIONS_HEIGHT,
    "model": "flux",
    "nologo": "true",
}
IMAGE_TIMEOUT = aiohttp.ClientTimeout(total=30)
MAX_RETRIES = 3

ANIME_SERIES = [
    "Naruto", "One Piece", "Demon Slayer", "Attack on Titan", "My Hero Academia",
    "Bleach", "Dragon Ball Z", "Hunter x Hunter", "Fullmetal Alchemist",
    "Sword Art Online", "Re:Zero", "Tokyo Ghoul", "Fairy Tail", "Black Clover",
    "Jujutsu Kaisen", "Chainsaw Man", "Spy x Family", "Violet Evergarden",
    "Overlord", "Konosuba",
]

WAIFU_NAMES_FIRST = [
    "Sakura", "Hinata", "Mikasa", "Nezuko", "Rem", "Emilia", "Zero Two", "Asuna",
    "Erza", "Rukia", "Nami", "Robin", "Esdeath", "Aqua", "Megumin", "Darkness",
    "Rias", "Akeno", "Kurisu", "Yuno",
]

HUSBANDO_NAMES_FIRST = [
    "Naruto", "Sasuke", "Levi", "Gojo", "Zenitsu", "Tanjiro", "Itachi", "Kakashi",
    "Madara", "Vegeta", "Goku", "Luffy", "Zoro", "Ichigo", "Edward", "Roy",
    "Todoroki", "Bakugo", "Killua", "Gon",
]

NAMES_LAST = [
    "Uzumaki", "Uchiha", "Haruno", "Hyuga", "Ackerman", "Kanroji", "Agatsuma",
    "Kamado", "Satoru", "Geto", "Yeager", "Arlert", "Mikan", "Emilia", "Subaru",
]


async def fetch_image_bytes(prompt: str) -> bytes | None:
    """
    Fetch image bytes from Pollinations.ai with retry logic.
    Tries up to MAX_RETRIES times. Returns raw PNG/JPEG bytes or None on total failure.
    Pollinations can be slow (5-15 s) so timeout is generous.
    """
    encoded = urllib.parse.quote(prompt, safe="")
    url = POLLINATIONS_BASE.format(prompt=encoded)

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            async with aiohttp.ClientSession(timeout=IMAGE_TIMEOUT) as session:
                async with session.get(url, params=POLLINATIONS_PARAMS) as resp:
                    if resp.status == 200:
                        data = await resp.read()
                        if len(data) > 1024:  # sanity-check: at least 1 KB
                            logger.info(
                                f"Pollinations: got {len(data)} bytes "
                                f"on attempt {attempt}"
                            )
                            return data
                        logger.warning(
                            f"Pollinations attempt {attempt}: response too small "
                            f"({len(data)} B)"
                        )
                    else:
                        logger.warning(
                            f"Pollinations attempt {attempt}: HTTP {resp.status}"
                        )
        except asyncio.TimeoutError:
            logger.warning(f"Pollinations attempt {attempt}: timed out after 30 s")
        except Exception as e:
            logger.warning(f"Pollinations attempt {attempt}: {e}")

        if attempt < MAX_RETRIES:
            await asyncio.sleep(2 * attempt)  # back-off: 2 s, 4 s

    logger.error("Pollinations: all retries exhausted — no image")
    return None


async def generate_character(rarity: str = None) -> dict | None:
    """Generate a new waifu/husbando character using Gemini + Pollinations.ai."""
    if not rarity:
        weights = [RARITY_TIERS[r]["weight"] for r in RARITY_ORDER]
        rarity = random.choices(RARITY_ORDER, weights=weights, k=1)[0]

    series = random.choice(ANIME_SERIES)
    gender = random.choice(["waifu", "husbando"])

    # --- Gemini: generate name, lore, image prompt ---
    try:
        model = genai.GenerativeModel(GEMINI_MODEL_PRIMARY)
        prompt = (
            f"Generate a fictional anime {gender} character for the series '{series}'. "
            f"The character should be {rarity} rarity in a collector card game. "
            f"Return ONLY a JSON object with these exact keys: "
            f"name (full name, anime-style), series, lore (2-3 sentence Jiraya-style backstory, "
            f"witty and in-character), "
            f"image_prompt (a detailed FLUX image generation prompt for a beautiful anime {gender}, "
            f"high quality illustration style, specific appearance details, no NSFW). "
            f"Be creative and unique."
        )
        response = model.generate_content(prompt)
        text = response.text.strip()

        json_match = re.search(r"\{.*\}", text, re.DOTALL)
        if not json_match:
            raise ValueError("No JSON found in Gemini response")
        char_data = json.loads(json_match.group())

        name = char_data.get(
            "name",
            f"{random.choice(WAIFU_NAMES_FIRST)} {random.choice(NAMES_LAST)}",
        )
        series_final = char_data.get("series", series)
        lore = char_data.get("lore", "A mysterious figure from the shadows of the ninja world.")
        image_prompt = char_data.get(
            "image_prompt",
            f"Beautiful anime {gender} character, high quality illustration",
        )
    except Exception as e:
        logger.error(f"Gemini generation failed: {e}")
        name_pool = WAIFU_NAMES_FIRST if gender == "waifu" else HUSBANDO_NAMES_FIRST
        name = f"{random.choice(name_pool)} {random.choice(NAMES_LAST)}"
        series_final = series
        lore = "A legendary figure whose story is yet to be written..."
        image_prompt = (
            f"Anime {gender} character, beautiful, high quality digital art, "
            f"colorful, detailed"
        )

    # --- Pollinations: generate image ---
    image_url = None
    image_bytes = await fetch_image_bytes(image_prompt)
    # image_bytes is stored per-spawn; we store None URL so spawn uses bytes path
    # The raw bytes are returned alongside the char dict for callers that need them.

    # --- Save to database ---
    db = get_db()
    try:
        insert_data = {
            "name": name,
            "series": series_final,
            "rarity": rarity,
            "lore": lore,
            "image_url": image_url or "",  # URL stays empty; bytes served fresh per spawn
            "is_active": True,
            "is_event": False,
            "gender": gender,
            "source": "ai_generated",
        }
        result = db.table("characters").insert(insert_data).execute()
        if result.data:
            char = result.data[0]
            char["_image_bytes"] = image_bytes  # pass bytes to caller
            await add_to_owner_collection(char["id"])
            logger.info(f"Auto-generated character: {name} ({rarity})")
            return char
    except Exception as e:
        logger.error(f"Failed to save generated character: {e}")

    return None


async def generate_image_for_spawn(
    image_prompt: str,
    status_message=None,
) -> bytes | None:
    """
    Fetch an image for a spawned character, showing a status message while waiting.
    `status_message` is a telegram Message object — will be deleted after fetch.
    Returns raw image bytes or None.
    """
    img_bytes = await fetch_image_bytes(image_prompt)
    if status_message:
        try:
            await status_message.delete()
        except Exception:
            pass
    return img_bytes


async def auto_generation_job(context) -> None:
    """Scheduled job: generate 1-2 new characters every N minutes."""
    logger.info("Running auto character generation job...")
    try:
        count = random.randint(1, 2)
        for _ in range(count):
            await generate_character()
    except Exception as e:
        logger.error(f"Auto generation job error: {e}")
