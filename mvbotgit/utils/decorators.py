# utils/decorators.py
import logging
from functools import wraps
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile # <--- ADD InputFile
from telegram.ext import ContextTypes
from telegram.constants import ChatMemberStatus, ParseMode
from telegram.error import BadRequest
from telegram.helpers import escape_markdown
import config
from database import db_premium
from keyboards import inline as keyboards
import os # <--- ADD os import

logger = logging.getLogger(__name__)

# Define the path to your QR code image
# Assuming qr_code.png is in the same directory as this script (decorators.py)
# Or, if it's in the 'keyboards' directory:
QR_CODE_IMAGE_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'keyboards', 'qr_code.png')
# If it's in a new 'assets' folder at the root of your project:
# PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# QR_CODE_IMAGE_PATH = os.path.join(PROJECT_ROOT, 'assets', 'qr_code.png')


def admin_only(func):
    @wraps(func)
    async def wrapped(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user_id = update.effective_user.id
        if user_id not in config.ADMIN_IDS:
            logger.warning(f"Unauthorized access attempt for admin command by user {user_id}")
            return
        return await func(update, context, *args, **kwargs)
    return wrapped

def check_channel_membership(func):
    # ... (no changes needed here)
    pass

def premium_only(func):
    """
    Decorator to restrict access to premium users only.
    Non-premium users will see payment details and an admin contact button.
    """
    @wraps(func)
    async def wrapped(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user = update.effective_user
        if not user:
            return

        if db_premium.is_premium_active(user.id):
            return await func(update, context, *args, **kwargs)
        else:
            logger.info(f"User {user.id} denied premium access. Showing payment options.")

            # Send the payment methods
            await update.effective_message.reply_text(
                config.PAYMENT_METHODS_TEXT,
                parse_mode=ParseMode.MARKDOWN_V2
            )

            # --- NEW: Send the local QR code image ---
            try:
                with open(QR_CODE_IMAGE_PATH, 'rb') as photo_file:
                    await update.effective_message.reply_photo(
                        photo=InputFile(photo_file), # <--- Use InputFile to send the local file
                        caption=config.AVAILABLE_PLANS_TEXT,
                        parse_mode=ParseMode.MARKDOWN_V2,
                        reply_markup=keyboards.payment_options_keyboard()
                    )
            except FileNotFoundError:
                logger.error(f"QR code image not found at {QR_CODE_IMAGE_PATH}")
                # Fallback if image is not found, send text only
                await update.effective_message.reply_text(
                    config.AVAILABLE_PLANS_TEXT,
                    parse_mode=ParseMode.MARKDOWN_V2,
                    reply_markup=keyboards.payment_options_keyboard()
                )
                await update.effective_message.reply_text(
                    "⚠️ Admin: QR code image not found. Please check `QR_CODE_IMAGE_PATH` in `decorators.py`.",
                    parse_mode=ParseMode.MARKDOWN_V2
                )
            except Exception as e:
                logger.error(f"Error sending QR code image: {e}")
                # Fallback to text if any other error occurs
                await update.effective_message.reply_text(
                    config.AVAILABLE_PLANS_TEXT,
                    parse_mode=ParseMode.MARKDOWN_V2,
                    reply_markup=keyboards.payment_options_keyboard()
                )

            return
    return wrapped