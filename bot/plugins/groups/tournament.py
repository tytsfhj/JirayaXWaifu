import logging
from datetime import datetime, timedelta
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from bot.database import get_db
from bot.utils.helpers import update_user_coins, log_transaction
from bot.utils.decorators import error_handler

logger = logging.getLogger(__name__)

TOURNAMENT_PRIZE = 1000


async def run_weekly_tournament(context):
    """Weekly tournament: reward top guesser in each group."""
    db = get_db()
    now = datetime.utcnow()
    week_ago = (now - timedelta(weeks=1)).isoformat()

    groups = db.table("groups").select("chat_id").eq("is_active", True).execute()
    for group in (groups.data or []):
        chat_id = group["chat_id"]
        # Get top guesser this week
        stats = (
            db.table("group_stats")
            .select("user_id, guess_count")
            .eq("chat_id", chat_id)
            .gt("week_start", week_ago)
            .order("guess_count", desc=True)
            .limit(1)
            .execute()
        )
        if not stats.data:
            continue

        winner_id = stats.data[0]["user_id"]
        wins = stats.data[0]["guess_count"]

        if wins == 0:
            continue

        user_res = db.table("users").select("first_name").eq("user_id", winner_id).execute()
        winner_name = user_res.data[0]["first_name"] if user_res.data else "Unknown"

        await update_user_coins(winner_id, TOURNAMENT_PRIZE)
        await log_transaction(winner_id, TOURNAMENT_PRIZE, f"tournament_win_{chat_id}")

        # Award tournament achievement
        db.table("user_achievements").insert({
            "user_id": winner_id,
            "achievement_key": f"tournament_winner_{now.strftime('%Y_W%W')}",
        }).execute()

        try:
            await context.bot.send_message(
                chat_id=chat_id,
                text=(
                    f"🏆 *Weekly Tournament Results!*\n\n"
                    f"🥇 Winner: **{winner_name}**\n"
                    f"📊 Catches this week: {wins}\n"
                    f"💰 Prize: {TOURNAMENT_PRIZE} coins\n\n"
                    f"Congratulations! New week, new competition! 🎉"
                ),
                parse_mode="Markdown",
            )
        except Exception as e:
            logger.warning(f"Could not send tournament results to {chat_id}: {e}")

        # Reset weekly stats
        db.table("group_stats").update({
            "guess_count": 0,
            "week_start": now.isoformat(),
        }).eq("chat_id", chat_id).execute()


async def post_weekly_activity_report(context):
    """Post weekly activity summary to all active groups."""
    db = get_db()
    groups = db.table("groups").select("chat_id, title").eq("is_active", True).execute()

    for group in (groups.data or []):
        chat_id = group["chat_id"]
        title = group.get("title", "this group")

        try:
            total_spawns = db.table("bounties").select("id", count="exact").execute().count or 0
            members = db.table("group_stats").select("user_id", count="exact").eq("chat_id", chat_id).execute().count or 0
            top_catcher_res = (
                db.table("group_stats")
                .select("user_id, guess_count")
                .eq("chat_id", chat_id)
                .order("guess_count", desc=True)
                .limit(1)
                .execute()
            )
            if top_catcher_res.data:
                tc = top_catcher_res.data[0]
                user_res = db.table("users").select("first_name").eq("user_id", tc["user_id"]).execute()
                tc_name = user_res.data[0]["first_name"] if user_res.data else "Unknown"
                top_line = f"🥇 Top Catcher: {tc_name} ({tc['guess_count']} catches)"
            else:
                top_line = "No activity this week"

            await context.bot.send_message(
                chat_id=chat_id,
                text=(
                    f"📊 *Weekly Activity Report*\n\n"
                    f"Active players: {members}\n"
                    f"{top_line}\n\n"
                    f"Keep catching! New bounties every day 🎯"
                ),
                parse_mode="Markdown",
            )
        except Exception as e:
            logger.warning(f"Could not post weekly report to {chat_id}: {e}")


def get_handlers():
    return []
