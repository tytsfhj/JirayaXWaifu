import logging
import random
import httpx
import google.generativeai as genai
from together import Together
from bot.config import (
    GEMINI_API_KEY, TOGETHER_API_KEY, GEMINI_MODEL_PRIMARY,
    TOGETHER_IMAGE_MODEL, RARITY_ORDER, RARITY_TIERS,
)
from bot.database import get_db
from bot.utils.helpers import add_to_owner_collection

logger = logging.getLogger(__name__)

genai.configure(api_key=GEMINI_API_KEY)
together_client = Together(api_key=TOGETHER_API_KEY)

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


async def generate_character(rarity: str = None) -> dict | None:
    """Generate a new waifu/husbando character using Gemini + Together AI."""
    if not rarity:
        weights = [RARITY_TIERS[r]["weight"] for r in RARITY_ORDER]
        rarity = random.choices(RARITY_ORDER, weights=weights, k=1)[0]

    series = random.choice(ANIME_SERIES)
    gender = random.choice(["waifu", "husbando"])

    try:
        model = genai.GenerativeModel(GEMINI_MODEL_PRIMARY)
        prompt = (
            f"Generate a fictional anime {gender} character for the series '{series}'. "
            f"The character should be {rarity} rarity in a collector card game. "
            f"Return ONLY a JSON object with these exact keys: "
            f"name (full name, anime-style), series, lore (2-3 sentence Jiraya-style backstory, witty and in-character), "
            f"image_prompt (a detailed FLUX image generation prompt for a beautiful anime {gender}, "
            f"high quality illustration style, specific appearance details, no NSFW). "
            f"Be creative and unique."
        )
        response = model.generate_content(prompt)
        text = response.text.strip()

        import json, re
        json_match = re.search(r'\{.*\}', text, re.DOTALL)
        if not json_match:
            raise ValueError("No JSON found in Gemini response")
        char_data = json.loads(json_match.group())

        name = char_data.get("name", f"{random.choice(WAIFU_NAMES_FIRST)} {random.choice(NAMES_LAST)}")
        series_final = char_data.get("series", series)
        lore = char_data.get("lore", "A mysterious figure from the shadows of the ninja world.")
        image_prompt = char_data.get("image_prompt", f"Beautiful anime {gender} character, high quality illustration")

    except Exception as e:
        logger.error(f"Gemini generation failed: {e}")
        name_pool = WAIFU_NAMES_FIRST if gender == "waifu" else HUSBANDO_NAMES_FIRST
        name = f"{random.choice(name_pool)} {random.choice(NAMES_LAST)}"
        series_final = series
        lore = "A legendary figure whose story is yet to be written..."
        image_prompt = f"Anime {gender} character, beautiful, high quality digital art, colorful, detailed"

    # Generate image
    image_url = None
    try:
        response = together_client.images.generate(
            prompt=image_prompt,
            model=TOGETHER_IMAGE_MODEL,
            width=512,
            height=768,
            steps=4,
            n=1,
        )
        if response.data:
            raw_url = response.data[0].url
            if raw_url:
                image_url = raw_url
    except Exception as e:
        logger.error(f"Together AI image generation failed: {e}")

    # Save to database
    db = get_db()
    try:
        insert_data = {
            "name": name,
            "series": series_final,
            "rarity": rarity,
            "lore": lore,
            "image_url": image_url or "",
            "is_active": True,
            "is_event": False,
            "gender": gender,
            "source": "ai_generated",
        }
        result = db.table("characters").insert(insert_data).execute()
        if result.data:
            char = result.data[0]
            await add_to_owner_collection(char["id"])
            logger.info(f"Auto-generated character: {name} ({rarity})")
            return char
    except Exception as e:
        logger.error(f"Failed to save generated character: {e}")

    return None


async def auto_generation_job(context):
    """Scheduled job: generate 1-2 new characters every 5 minutes."""
    logger.info("Running auto character generation job...")
    try:
        count = random.randint(1, 2)
        for _ in range(count):
            await generate_character()
    except Exception as e:
        logger.error(f"Auto generation job error: {e}")
