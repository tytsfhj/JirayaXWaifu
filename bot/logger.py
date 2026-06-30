import logging
import traceback
from logging.handlers import RotatingFileHandler
from telegram import Bot
from bot.config import LOG_CHANNEL, BOT_TOKEN

_bot: Bot | None = None

def setup_logging():
    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    root = logging.getLogger()
    root.setLevel(logging.INFO)

    console = logging.StreamHandler()
    console.setFormatter(fmt)
    root.addHandler(console)

    fh = RotatingFileHandler("bot.log", maxBytes=5_000_000, backupCount=3)
    fh.setFormatter(fmt)
    root.addHandler(fh)

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("telegram").setLevel(logging.WARNING)
    logging.getLogger("apscheduler").setLevel(logging.WARNING)


async def send_log(text: str):
    global _bot
    try:
        if _bot is None:
            _bot = Bot(token=BOT_TOKEN)
        await _bot.send_message(
            chat_id=LOG_CHANNEL,
            text=text[:4000],
            parse_mode=None,
        )
    except Exception as e:
        logging.getLogger(__name__).warning(f"Could not send log to channel: {e}")


async def log_error(handler_name: str, user_id: int | None, chat_id: int | None, exc: Exception):
    logger = logging.getLogger(handler_name)
    tb = traceback.format_exc()
    logger.error(f"user={user_id} chat={chat_id} error={exc}\n{tb}")
    msg = (
        f"⚠️ ERROR in {handler_name}\n"
        f"User: {user_id} | Chat: {chat_id}\n"
        f"Error: {type(exc).__name__}: {exc}\n"
        f"<pre>{tb[-1000:]}</pre>"
    )
    await send_log(msg)
