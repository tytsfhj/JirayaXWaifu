import logging
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler, MessageHandler, filters
from bot.database import get_db
from bot.config import RARITY_ORDER, OWNER_ID
from bot.utils.helpers import add_to_owner_collection
from bot.utils.decorators import sudo_or_owner, owner_only, error_handler

logger = logging.getLogger(__name__)

_pending_uploads: dict = {}


@sudo_or_owner
@error_handler
async def uploadchar_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start the character upload process."""
    user = update.effective_user
    _pending_uploads[user.id] = {"step": "awaiting_image"}
    await update.effective_message.reply_text(
        "📸 *Character Upload Mode*\n\n"
        "Step 1: Send me the character's **image** (as a photo).\n\n"
        "Send /cancelupload to cancel.",
        parse_mode="Markdown",
    )


@error_handler
async def cancelupload_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    _pending_uploads.pop(user.id, None)
    await update.effective_message.reply_text("Upload cancelled.")


@error_handler
async def handle_upload_flow(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message

    if user.id not in _pending_uploads:
        return

    state = _pending_uploads[user.id]
    step = state.get("step")

    if step == "awaiting_image":
        if not message.photo:
            await message.reply_text("Please send a photo!")
            return
        photo = message.photo[-1]
        file = await context.bot.get_file(photo.file_id)
        state["image_url"] = file.file_path
        state["step"] = "awaiting_name"
        await message.reply_text("✅ Image received!\nStep 2: Send the character's **name**.")

    elif step == "awaiting_name":
        state["name"] = message.text.strip()
        state["step"] = "awaiting_series"
        await message.reply_text("✅ Name set!\nStep 3: Send the **anime/series** name.")

    elif step == "awaiting_series":
        state["series"] = message.text.strip()
        state["step"] = "awaiting_rarity"
        rarity_list = "\n".join(f"• {r}" for r in RARITY_ORDER)
        await message.reply_text(
            f"✅ Series set!\nStep 4: Send the **rarity**:\n{rarity_list}"
        )

    elif step == "awaiting_rarity":
        rarity = message.text.strip().title()
        if rarity not in RARITY_ORDER:
            await message.reply_text(f"❌ Invalid rarity! Choose from: {', '.join(RARITY_ORDER)}")
            return
        state["rarity"] = rarity
        state["step"] = "awaiting_lore"
        await message.reply_text(
            "✅ Rarity set!\nStep 5: Send the **lore** (backstory) for this character. "
            "Send `-` to auto-generate with Gemini."
        )

    elif step == "awaiting_lore":
        lore = message.text.strip()
        if lore == "-":
            try:
                import google.generativeai as genai
                from bot.config import GEMINI_API_KEY, GEMINI_MODEL_PRIMARY
                genai.configure(api_key=GEMINI_API_KEY)
                model = genai.GenerativeModel(GEMINI_MODEL_PRIMARY)
                resp = model.generate_content(
                    f"Write a 2-3 sentence Jiraya-style witty backstory for an anime character named "
                    f"'{state['name']}' from '{state['series']}'. Keep it in Jiraya's voice."
                )
                lore = resp.text.strip()
            except Exception as e:
                lore = "A legendary figure whose power surpasses imagination."
                logger.error(f"Lore gen failed: {e}")

        state["lore"] = lore

        # Save to DB
        db = get_db()
        try:
            result = db.table("characters").insert({
                "name": state["name"],
                "series": state["series"],
                "rarity": state["rarity"],
                "lore": state["lore"],
                "image_url": state.get("image_url", ""),
                "is_active": True,
                "is_event": False,
                "source": "manual_upload",
            }).execute()

            if result.data:
                char = result.data[0]
                await add_to_owner_collection(char["id"])
                await message.reply_text(
                    f"✅ *Character uploaded successfully!*\n\n"
                    f"**{char['name']}** (ID: {char['id']})\n"
                    f"Series: {char['series']}\n"
                    f"Rarity: {char['rarity']}",
                    parse_mode="Markdown",
                )
        except Exception as e:
            await message.reply_text(f"❌ Failed to save character: {e}")
            logger.error(f"Character upload DB error: {e}")

        _pending_uploads.pop(user.id, None)


def get_handlers():
    return [
        CommandHandler("uploadchar", uploadchar_command),
        CommandHandler("cancelupload", cancelupload_command),
        MessageHandler(
            (filters.PHOTO | filters.TEXT) & ~filters.COMMAND,
            handle_upload_flow,
        ),
    ]
