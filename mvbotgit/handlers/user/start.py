# handlers/user/start.py
import logging # Added logging import
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from telegram.constants import ParseMode
from keyboards.reply import main_reply_keyboard
# middleware is not directly imported here to protect start, it's handled globally in main.py
from utils.decorators import premium_only
from database import db_premium
from datetime import datetime, timedelta, timezone
from telegram.helpers import escape_markdown
from keyboards import inline as keyboards # Also added this import here for myplan_command's fallback

# Import the search functions to be called directly
from .search import search_movie, search_series

logger = logging.getLogger(__name__) # Initialize logger

# NO DECORATOR on the function itself, as the middleware handles it.
# The middleware will run BEFORE this function is ever called.
@premium_only
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handles the /start command. It now also processes deep links.
    """
    # --- DEEP LINKING LOGIC ---
    if context.args:
        # A deep link was used, e.g., /start mv_Inception
        payload = context.args[0]
        
        if payload.startswith("mv_"):
            # This is a movie deep link
            movie_name_encoded = payload.replace("mv_", "", 1)
            # Replace underscores back with spaces for the search
            movie_name = movie_name_encoded.replace("_", " ")
            
            # We need to manually set the context.args for the search function
            context.args = movie_name.split()
            await update.effective_message.reply_text(f"🎬 Searching for movie: {movie_name}...")
            await search_movie(update, context)
            return # Stop further execution

        elif payload.startswith("sr_"):
            # This is a series deep link
            series_name_encoded = payload.replace("sr_", "", 1)
            series_name = series_name_encoded.replace("_", " ")

            context.args = series_name.split()
            await update.effective_message.reply_text(f"📺 Searching for series: {series_name}...")
            await search_series(update, context)
            return # Stop further execution

    # --- REGULAR /start LOGIC ---
    # If no deep link was found, or if it was an invalid format, show the normal welcome message.
    await update.effective_message.reply_text(
        "🎉 Welcome to the Cineverse Bot!\n\n"
        "Use the menu below to find movies and series.",
        reply_markup=main_reply_keyboard()
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Displays detailed help information using correctly escaped MarkdownV2."""
    text = r"""
📖 *Cineverse Bot Help*

Here's how to use the bot:

*Navigation*
Use the buttons at the bottom of the screen to browse content\.

*Quick Search Commands*
🔹 `/mv <name>` \- Search for a movie\.
   *Example: `/mv inception`*

🔹 `/sr <name>` \- Search for a series\.
   *Example: `/sr breaking bad`*

*Premium Access*
⭐️ Become a premium member to enjoy full access\. Use `/myplan` to check your subscription status\.
"""
    await update.effective_message.reply_text(
        text,
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=main_reply_keyboard()
    )

@premium_only
async def myplan_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Displays the user's premium plan details, including remaining time and expiry date.
    """
    user_id = update.effective_user.id
    user_data = db_premium.get_premium_user(user_id)

    logger.info(f"myplan_command called for user {user_id}. Raw user_data: {user_data}")

    if not user_data:
        # This should be caught by @premium_only, but as a fallback:
        logger.warning(f"No premium data found for user {user_id} in myplan_command.")
        await update.effective_message.reply_text(
            "😔 You are not a premium member or your plan has expired.\n"
            "Please upgrade to access premium features.",
            parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=keyboards.payment_options_keyboard()
        )
        return

    # Check if 'expiry_date' exists and is valid
    expiry_date_str = user_data.get('expiry_date')
    if not expiry_date_str:
        logger.error(f"Premium data for user {user_id} missing 'expiry_date'. Data: {user_data}")
        await update.effective_message.reply_text(
            "⚠️ Your premium plan data is incomplete. Please contact support.",
            parse_mode=ParseMode.MARKDOWN_V2
        )
        return

    try:
        expiry_dt_utc = datetime.fromisoformat(expiry_date_str)
    except ValueError as e:
        logger.error(f"Failed to parse expiry_date '{expiry_date_str}' for user {user_id}: {e}")
        await update.effective_message.reply_text(
            "⚠️ There was an error reading your premium plan expiry. Please contact support.",
            parse_mode=ParseMode.MARKDOWN_V2
        )
        return
    
    now_utc = datetime.now(timezone.utc)
    
    logger.info(f"User {user_id} - Expiry UTC: {expiry_dt_utc}, Current UTC: {now_utc}")

    # Convert to Myanmar local time for display (UTC+6:30)
    # Ensure correct timezone object creation
    myanmar_tz = timezone(timedelta(hours=6, minutes=30))
    expiry_dt_local = expiry_dt_utc.astimezone(myanmar_tz)
    
    time_left = expiry_dt_utc - now_utc

    days = time_left.days
    seconds_remaining = time_left.seconds
    hours = seconds_remaining // 3600
    minutes = (seconds_remaining % 3600) // 60
    
    time_left_str = ""
    expiry_message = ""

    if time_left.total_seconds() <= 0: # Check if total_seconds is non-positive
        time_left_str = "Expired"
        expiry_message = "*Expired*"
    elif days == 0 and hours == 0 and minutes < 1:
        time_left_str = "Less than a minute"
        expiry_message = f"`{expiry_dt_local.strftime('%d-%m-%Y ⏰ %H:%M:%S %p')}`"
    else:
        # Only show days if > 0, otherwise start from hours
        parts = []
        if days > 0:
            parts.append(f"{days} days")
        if hours > 0:
            parts.append(f"{hours} hours")
        if minutes > 0:
            parts.append(f"{minutes} minutes")
        
        if not parts: # Handle case of very short duration, e.g., only seconds left
            time_left_str = "Less than a minute"
        else:
            time_left_str = ", ".join(parts)

        expiry_message = f"`{expiry_dt_local.strftime('%d-%m-%Y ⏰ %I:%M:%S %p')}`" # Corrected %p for AM/PM

    # Use escape_markdown for username and time_left_str
    username_display = escape_markdown(user_data.get("username", f"User {user_id}"), version=2) # Fallback to User ID
    time_left_display = escape_markdown(time_left_str, version=2)

    text = f"""
⭐️ *Premium\_User\_Info*
👤 User Name: {username_display}
🪪 User ID: `{user_id}`
⏰ Premium Member Time Left: *{time_left_display}*
⏳ Expiry Date: {expiry_message}
"""
    await update.effective_message.reply_text(
        text,
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=main_reply_keyboard()
    )


start_handler = CommandHandler("start", start)
help_handler = CommandHandler("help", help_command)
myplan_handler = CommandHandler("myplan", myplan_command)