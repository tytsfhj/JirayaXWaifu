from telegram import InlineKeyboardButton, InlineKeyboardMarkup


HELP_CATEGORIES = [
    ("🎴 Characters",  "help:characters"),
    ("🎮 Gameplay",    "help:gameplay"),
    ("💰 Economy",     "help:economy"),
    ("🏆 Progression", "help:progression"),
    ("🤖 Jiraya AI",   "help:chatbot"),
    ("⚙️ Admin",       "help:admin"),
]

HELP_TEXTS = {
    "characters": (
        "🎴 *Character Commands*\n\n"
        "/harem — View your character collection\n"
        "/char `<id>` — View a character's details\n"
        "/fuse `<id1>` `<id2>` `<id3>` — Fuse 3 same-rarity chars into a higher one\n"
        "/levelup `<id>` — Level up an owned character (costs coins)\n"
        "/wish add/remove/list — Manage your wishlist\n"
        "/reportchar `<id>` `<reason>` — Report a broken/wrong character\n"
    ),
    "gameplay": (
        "🎮 *Gameplay Commands*\n\n"
        "/guess `<name>` — Guess the currently spawned character\n"
        "/duel @user — Challenge someone to a duel\n"
        "/trade @user `<your_id>` `<their_id>` — Propose a trade\n"
        "/auction list — View active auctions\n"
        "/auction start `<char_id>` `<start_bid>` — List a character for auction\n"
        "/auction bid `<auction_id>` `<amount>` — Bid on an auction\n"
        "/bounty — View current bounties\n"
        "/quest — View your daily quests\n"
    ),
    "economy": (
        "💰 *Economy Commands*\n\n"
        "/daily — Claim your daily coins (streak bonus applies)\n"
        "/streak — Check your current streak\n"
        "/shop — Browse and buy items\n"
        "/gacha — Pull a random character (coin cost)\n"
        "/gift @user `<coins|char_id>` — Gift coins or a character\n"
        "/referral — Get your referral invite link\n"
        "/requestpremium — Request premium membership\n"
        "/profile — View your stats and balance\n"
    ),
    "progression": (
        "🏆 *Progression Commands*\n\n"
        "/profile — View your rank, badges, and stats\n"
        "/leaderboard — Global and group leaderboards\n"
        "/achievements — View your earned badges\n"
        "/prestige — Reset for a permanent prestige badge\n"
        "/notebook — Jiraya's report on your stats\n"
        "/whatsnew — View the latest changelog\n"
    ),
    "chatbot": (
        "🤖 *Jiraya AI Commands*\n\n"
        "Jiraya responds when you mention: jiraya, master, sensei\n"
        "Or reply directly to his messages.\n\n"
        "/prophecy — Get a random Jiraya-style prophecy\n"
        "/notebook — Jiraya narrates your game stats\n"
        "/language — Set your preferred language\n"
        "/jiraya on|off — Toggle Jiraya in this group (group owner only)\n"
        "/setmode normal|sage|story|pervy — Change Jiraya's mode (group owner)\n"
    ),
    "admin": (
        "⚙️ *Admin Commands*\n\n"
        "*Owner only:*\n"
        "/givecoin @user `<amount>` — Grant coins\n"
        "/givechar @user `<char_id>` — Grant a character\n"
        "/addpremium @user `<duration>` — Grant premium (2h, 7d, 3m)\n"
        "/revokepremium @user — Remove premium\n"
        "/addsudo @user / /removesudo @user\n"
        "/ban @user / /unban @user\n"
        "/broadcast `<message>` — Send to all users\n"
        "/uploadchar — Upload a new character\n"
        "/maintenance on|off — Toggle maintenance mode\n\n"
        "*Sudo:*\n"
        "/ban, /unban, /broadcast, /uploadchar, /setbounty\n"
    ),
}


def help_categories_keyboard() -> InlineKeyboardMarkup:
    rows = []
    cats = list(HELP_CATEGORIES)
    for i in range(0, len(cats), 3):
        row = [InlineKeyboardButton(name, callback_data=cb) for name, cb in cats[i:i+3]]
        rows.append(row)
    rows.append([
        InlineKeyboardButton("🔙 Back", callback_data="menu:main"),
        InlineKeyboardButton("❌ Close", callback_data="menu:close"),
    ])
    return InlineKeyboardMarkup(rows)


def help_section_keyboard(section: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🔙 Help Menu", callback_data="menu:help"),
            InlineKeyboardButton("🏠 Main Menu", callback_data="menu:main"),
        ]
    ])
