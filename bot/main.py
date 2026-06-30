import logging
import asyncio
from telegram import Update
from telegram.ext import Application, ApplicationBuilder, ContextTypes

from bot.config import BOT_TOKEN, WEBHOOK_URL, PORT, AUTO_GEN_INTERVAL_MINUTES
from bot.logger import setup_logging, log_error
from bot.cache import get_redis

logger = logging.getLogger(__name__)


def _load_all_handlers(app: Application):
    """Register all plugin handlers."""
    from bot.plugins.groups.start import get_handlers as start_handlers
    from bot.plugins.characters.spawn import get_handlers as spawn_handlers
    from bot.plugins.characters.collection import get_handlers as collection_handlers
    from bot.plugins.characters.admin_chars import get_handlers as admin_char_handlers
    from bot.plugins.characters.gen import get_handlers as gen_handlers
    from bot.plugins.economy.daily import get_handlers as daily_handlers
    from bot.plugins.economy.shop import get_handlers as shop_handlers
    from bot.plugins.economy.gacha import get_handlers as gacha_handlers
    from bot.plugins.economy.gift import get_handlers as gift_handlers
    from bot.plugins.economy.premium import get_handlers as premium_handlers
    from bot.plugins.duel.duel import get_handlers as duel_handlers
    from bot.plugins.trade.trade import get_handlers as trade_handlers
    from bot.plugins.gameplay.wishlist import get_handlers as wishlist_handlers
    from bot.plugins.gameplay.bounty import get_handlers as bounty_handlers
    from bot.plugins.gameplay.auction import get_handlers as auction_handlers
    from bot.plugins.gameplay.referral import get_handlers as referral_handlers
    from bot.plugins.progression.quests import get_handlers as quest_handlers
    from bot.plugins.progression.achievements import get_handlers as achievement_handlers
    from bot.plugins.progression.leaderboard import get_handlers as leaderboard_handlers
    from bot.plugins.progression.profile import get_handlers as profile_handlers
    from bot.plugins.chatbot.jiraya import get_handlers as chatbot_handlers
    from bot.plugins.admin.admin import get_handlers as admin_handlers
    from bot.plugins.groups.feedback import get_handlers as feedback_handlers

    all_handlers = (
        start_handlers()
        + gen_handlers()
        + admin_handlers()
        + admin_char_handlers()
        + spawn_handlers()
        + collection_handlers()
        + daily_handlers()
        + shop_handlers()
        + gacha_handlers()
        + gift_handlers()
        + premium_handlers()
        + duel_handlers()
        + trade_handlers()
        + wishlist_handlers()
        + bounty_handlers()
        + auction_handlers()
        + referral_handlers()
        + quest_handlers()
        + achievement_handlers()
        + leaderboard_handlers()
        + profile_handlers()
        + feedback_handlers()
        + chatbot_handlers()  # Must be last (catch-all message handler)
    )

    for handler in all_handlers:
        app.add_handler(handler)

    logger.info(f"Registered {len(all_handlers)} handlers")


def _register_jobs(app: Application):
    """Register all scheduled background jobs."""
    jq = app.job_queue

    # Auto character generation every 5 minutes
    from bot.plugins.characters.ai_gen import auto_generation_job
    jq.run_repeating(auto_generation_job, interval=AUTO_GEN_INTERVAL_MINUTES * 60, first=60)

    # Premium expiry check every hour
    from bot.plugins.economy.premium import expire_premium_job
    jq.run_repeating(expire_premium_job, interval=3600, first=300)

    # Bounty generation job — daily check every hour
    from bot.plugins.gameplay.bounty import post_bounty_jobs
    jq.run_repeating(post_bounty_jobs, interval=3600, first=120)

    # Settle auctions every 15 minutes
    from bot.plugins.gameplay.auction import settle_auctions_job
    jq.run_repeating(settle_auctions_job, interval=900, first=180)

    # Weekly tournament — every Monday at 09:00 UTC
    from bot.plugins.groups.tournament import run_weekly_tournament, post_weekly_activity_report
    jq.run_daily(run_weekly_tournament, time=__import__("datetime").time(9, 0), days=(0,))
    jq.run_daily(post_weekly_activity_report, time=__import__("datetime").time(10, 0), days=(0,))

    # Inactivity reminders — daily
    from bot.plugins.chatbot.jiraya import inactivity_reminder_job
    jq.run_daily(inactivity_reminder_job, time=__import__("datetime").time(12, 0))

    logger.info("All scheduled jobs registered")


async def _global_error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    """Global error handler — logs all unhandled exceptions."""
    exc = context.error
    if exc is None:
        return

    user_id = None
    chat_id = None
    if isinstance(update, Update):
        user_id = update.effective_user.id if update.effective_user else None
        chat_id = update.effective_chat.id if update.effective_chat else None

    await log_error("global_error_handler", user_id, chat_id, exc)


async def post_init(app: Application):
    """Called after Application is initialized."""
    logger.info("Running post-init setup...")

    # Seed shop items (graceful — skip if tables not ready)
    try:
        from bot.plugins.economy.shop import seed_shop_items
        await seed_shop_items()
    except Exception as e:
        logger.warning(f"Shop seed skipped (DB tables may not exist yet): {e}")
        logger.warning("Run python setup_db.py to apply schema, then restart the bot.")

    logger.info("Post-init complete")


def build_app() -> Application:
    app = (
        ApplicationBuilder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    _load_all_handlers(app)
    _register_jobs(app)
    app.add_error_handler(_global_error_handler)

    return app


def main():
    setup_logging()
    logger.info("=" * 50)
    logger.info("Starting Jiraya X Waifu Bot...")
    logger.info("=" * 50)

    app = build_app()

    if WEBHOOK_URL:
        logger.info(f"Starting in WEBHOOK mode on port {PORT}")
        app.run_webhook(
            listen="0.0.0.0",
            port=PORT,
            url_path=BOT_TOKEN,
            webhook_url=f"{WEBHOOK_URL}/{BOT_TOKEN}",
            allowed_updates=Update.ALL_TYPES,
        )
    else:
        logger.info("Starting in POLLING mode (development)")
        app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == "__main__":
    main()
