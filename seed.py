"""Seed script: populate Supabase with starter characters and shop items."""
import os
import sys
from dotenv import load_dotenv

load_dotenv()

from supabase import create_client

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_KEY"]

db = create_client(SUPABASE_URL, SUPABASE_KEY)

STARTER_CHARACTERS = [
    # Common
    {"name": "Konohamaru Sarutobi", "series": "Naruto", "rarity": "Common", "gender": "husbando", "lore": "Naruto's enthusiastic student who never gives up, just like his sensei — though his jutsu still needs work, bhai!"},
    {"name": "Ino Yamanaka", "series": "Naruto", "rarity": "Common", "gender": "waifu", "lore": "The Yamanaka clan princess who can invade your mind — and your heart, if you're not careful!"},
    {"name": "Choji Akimichi", "series": "Naruto", "rarity": "Common", "gender": "husbando", "lore": "Never underestimate a man who fights with the power of snacks — this one will surprise you every time."},
    {"name": "Usopp", "series": "One Piece", "rarity": "Common", "gender": "husbando", "lore": "The bravest coward on the seas — his nose grows with his tales, but his courage grows with his bonds."},
    {"name": "Nami", "series": "One Piece", "rarity": "Common", "gender": "waifu", "lore": "The navigator who charts impossible courses — though her treasure obsession might chart a course to your wallet."},
    # Uncommon
    {"name": "Rock Lee", "series": "Naruto", "rarity": "Uncommon", "gender": "husbando", "lore": "No genjutsu, no ninjutsu — just pure taijutsu and more determination than anyone deserves. A true underdog tale!"},
    {"name": "Erza Scarlet", "series": "Fairy Tail", "rarity": "Uncommon", "gender": "waifu", "lore": "The Titania who requips armors like most people change outfits — terrifying in battle, surprisingly cake-obsessed off it."},
    {"name": "Zenitsu Agatsuma", "series": "Demon Slayer", "rarity": "Uncommon", "gender": "husbando", "lore": "Useless when awake, unstoppable when asleep — this Thunder Breathing user's unconscious form is legend, bhai!"},
    {"name": "Rem", "series": "Re:Zero", "rarity": "Uncommon", "gender": "waifu", "lore": "The blue-haired maid who would reset time itself for the one she loves. Nobody is ever truly alone when Rem is around."},
    # Rare
    {"name": "Kakashi Hatake", "series": "Naruto", "rarity": "Rare", "gender": "husbando", "lore": "The Copy Ninja who made tardiness into an art form — always arriving late with an excellent excuse about rival ninjas."},
    {"name": "Mikasa Ackerman", "series": "Attack on Titan", "rarity": "Rare", "gender": "waifu", "lore": "The world's greatest soldier who turns every battlefield into a masterclass in overwhelming force. Ackerman clan, bhai!"},
    {"name": "Levi Ackerman", "series": "Attack on Titan", "rarity": "Rare", "gender": "husbando", "lore": "Humanity's strongest soldier who cleans crime scenes with the same intensity he fights titans. Tch."},
    {"name": "Asuna Yuuki", "series": "Sword Art Online", "rarity": "Rare", "gender": "waifu", "lore": "Lightning Flash Asuna — her rapier strikes are faster than thought, and her cooking in-game is legendary."},
    {"name": "Zero Two", "series": "Darling in the FranXX", "rarity": "Rare", "gender": "waifu", "lore": "The oni-horned pilot who called her partner Darling first and asked questions later. Wild, wonderful, irreplaceable."},
    # Epic
    {"name": "Itachi Uchiha", "series": "Naruto", "rarity": "Epic", "gender": "husbando", "lore": "The man who bore the weight of an entire village's sins with a smile and red eyes that see through every lie. The truest shadow warrior."},
    {"name": "Killua Zoldyck", "series": "Hunter x Hunter", "rarity": "Epic", "gender": "husbando", "lore": "Born an assassin, chose friendship instead — his lightning-fast hands and sharper heart make him the best tag partner alive."},
    {"name": "Esdeath", "series": "Akame ga Kill!", "rarity": "Epic", "gender": "waifu", "lore": "The Ice Queen general whose love is as intense as her cruelty — falling for her is both the best and most dangerous thing possible."},
    {"name": "Gojo Satoru", "series": "Jujutsu Kaisen", "rarity": "Epic", "gender": "husbando", "lore": "The honored one who is simultaneously the strongest and most dramatic man in jujutsu society. Six Eyes, no consequences."},
    # Legendary
    {"name": "Madara Uchiha", "series": "Naruto", "rarity": "Legendary", "gender": "husbando", "lore": "Even death couldn't stop this man — he came back just to prove a point. The pinnacle of Uchiha ambition made flesh."},
    {"name": "Nezuko Kamado", "series": "Demon Slayer", "rarity": "Legendary", "gender": "waifu", "lore": "The demon who chose humanity — her bamboo muzzle hides a smile that would melt even the coldest Hashira's heart."},
    {"name": "Edward Elric", "series": "Fullmetal Alchemist", "rarity": "Legendary", "gender": "husbando", "lore": "The Fullmetal Alchemist who gave an arm and a leg — literally — to bring back what was lost. Equivalent exchange, always."},
    # Mythic
    {"name": "Jiraya (Toad Sage)", "series": "Naruto", "rarity": "Mythic", "gender": "husbando", "lore": "The legendary Gallant Jiraiya — Sannin, author, mentor, and the greatest pervy sage the world has ever known. Dattebayo!"},
    {"name": "Kaguya Otsutsuki", "series": "Naruto", "rarity": "Mythic", "gender": "waifu", "lore": "The progenitor of all chakra — a goddess who predates civilization itself. Even Jiraya has to respect that kind of power."},
]

DEFAULT_SHOP_ITEMS = [
    {"name": "Re-roll Spawn",    "description": "Force a new character spawn in this group",  "price": 50,  "item_type": "reroll",       "value": "1", "is_active": True},
    {"name": "Streak Shield",    "description": "Protects your daily streak once",            "price": 100, "item_type": "streak_shield", "value": "1", "is_active": True},
    {"name": "Guess Boost",      "description": "Earn 2x coins for the next 10 guesses",     "price": 200, "item_type": "guess_boost",   "value": "10","is_active": True},
    {"name": "Rarity Boost",     "description": "Next spawn guaranteed Rare+",               "price": 500, "item_type": "rarity_boost",  "value": "1", "is_active": True},
    {"name": "Extra Gacha Pull", "description": "One extra gacha pull",                       "price": 300, "item_type": "gacha_pull",    "value": "1", "is_active": True},
    {"name": "XP Boost",         "description": "2x leveling speed for 24 hours",            "price": 150, "item_type": "xp_boost",      "value": "24","is_active": True},
]


def seed_characters():
    print("Seeding starter characters...")
    for char in STARTER_CHARACTERS:
        char_data = {
            "name": char["name"],
            "series": char["series"],
            "rarity": char["rarity"],
            "gender": char.get("gender", "waifu"),
            "lore": char.get("lore", ""),
            "image_url": "",
            "is_active": True,
            "is_event": False,
            "source": "seed",
        }
        try:
            result = db.table("characters").insert(char_data).execute()
            if result.data:
                print(f"  ✓ {char['name']} ({char['rarity']})")
        except Exception as e:
            print(f"  ✗ {char['name']}: {e}")


def seed_shop():
    print("\nSeeding shop items...")
    existing = db.table("shop_items").select("id").execute()
    if existing.data:
        print("  Shop already seeded, skipping.")
        return
    for item in DEFAULT_SHOP_ITEMS:
        try:
            db.table("shop_items").insert(item).execute()
            print(f"  ✓ {item['name']} ({item['price']} coins)")
        except Exception as e:
            print(f"  ✗ {item['name']}: {e}")


def seed_owner():
    """Register the owner user."""
    owner_id = int(os.environ.get("OWNER_ID", "0"))
    if owner_id:
        try:
            db.table("users").upsert({
                "user_id": owner_id,
                "username": "owner",
                "first_name": "Owner",
                "coins": 999999999,
                "is_premium": True,
                "rank": "Hokage",
            }).execute()
            print(f"\n  ✓ Owner user registered (ID: {owner_id})")
        except Exception as e:
            print(f"  ✗ Owner registration: {e}")


if __name__ == "__main__":
    print("=" * 50)
    print("Jiraya X Waifu — Seed Script")
    print("=" * 50)
    seed_owner()
    seed_characters()
    seed_shop()
    print("\n✅ Seeding complete!")
