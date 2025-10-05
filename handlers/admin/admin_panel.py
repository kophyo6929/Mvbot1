# handlers/admin/admin_panel.py
import logging, uuid
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import (
    ContextTypes, ConversationHandler, CommandHandler,
    CallbackQueryHandler, MessageHandler, filters,
)
from database import db_handler, db_premium
from keyboards import inline as keyboards
from keyboards.reply import done_uploading_reply_keyboard, main_reply_keyboard # Ensure main_reply_keyboard is imported
from utils import constants as const
from utils.decorators import admin_only
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)

# --- Entry Point ---
@admin_only
async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Welcome to the Admin Panel. Choose an action:", reply_markup=keyboards.admin_panel_keyboard())
    return const.SELECTING_ACTION

# --- Add Content Flow ---
async def start_add_content(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    content_type = "Movie" if query.data == const.CALLBACK_ADMIN_ADD_MOVIE else "Series"
    context.user_data['content_type'] = content_type
    context.user_data['videos'] = []
    context.user_data['seasons'] = {}
    await query.edit_message_text(f"🎬 Send the name for the new {content_type}.", reply_markup=keyboards.cancel_keyboard())
    return const.GET_NAME

async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data['name'] = update.message.text
    await update.message.reply_text(f"🖼️ Great! Now, send the cover photo for '{context.user_data['name']}'.", reply_markup=keyboards.cancel_keyboard())
    return const.GET_PHOTO

async def get_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data['cover_photo'] = update.message.photo[-1].file_id
    await update.message.reply_text("🗓️ Got it. Now, please enter the release year (e.g., 2023).", reply_markup=keyboards.cancel_keyboard())
    return const.GET_YEAR

async def get_year(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        context.user_data['year'] = int(update.message.text)
        await update.message.reply_text(
            "📚 Enter the categories for this item, separated by commas.\n"
            "Example: `Action, Comedy, Sci-Fi`",
            parse_mode='Markdown',
            reply_markup=keyboards.cancel_keyboard()
        )
        return const.GET_CATEGORIES
    except ValueError:
        await update.message.reply_text("❌ Invalid year. Please enter a number (e.g., 2023).")
        return const.GET_YEAR

async def get_categories(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Stores categories and asks for the delete timer."""
    categories_raw = update.message.text
    categories_list = [cat.strip().capitalize() for cat in categories_raw.split(',')]
    context.user_data['categories'] = categories_list
    await update.message.reply_text(
        "⏳ Enter the auto-delete timer in minutes (e.g., 15). Enter 0 for no timer.",
        reply_markup=keyboards.cancel_keyboard()
    )
    return const.GET_TIMER

async def get_timer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        timer = int(update.message.text)
        context.user_data['timer'] = timer
        if context.user_data['content_type'] == "Movie":
            await update.message.reply_text("🎥 Please forward the movie file(s). Click 'Done Uploading' below when finished.", reply_markup=done_uploading_reply_keyboard())
            return const.GET_CONTENT_VIDEOS
        else:
            await update.message.reply_text("🔢 How many seasons does this series have?", reply_markup=keyboards.cancel_keyboard())
            return const.GET_SERIES_SEASON_COUNT
    except ValueError:
        await update.message.reply_text("❌ Invalid timer. Please enter a number (e.g., 15).")
        return const.GET_TIMER

async def get_content_videos(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.message.video:
        context.user_data['videos'].append(update.message.video.file_id)
        await update.message.reply_text(f"✅ Video #{len(context.user_data['videos'])} received. Forward more or click Done.")
    return const.GET_CONTENT_VIDEOS

async def get_season_count(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        count = int(update.message.text)
        if count <= 0: raise ValueError()
        context.user_data['season_total'] = count
        context.user_data['current_season'] = 1
        await update.message.reply_text(f"🎥 Forward all episodes for **Season 1**. Click 'Done Uploading' below when finished.", reply_markup=done_uploading_reply_keyboard(), parse_mode='Markdown')
        return const.GET_SERIES_EPISODES
    except ValueError:
        await update.message.reply_text("❌ Invalid number. Please enter a positive integer.")
        return const.GET_SERIES_SEASON_COUNT

async def get_series_episodes(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    season_key = str(context.user_data['current_season'])
    if season_key not in context.user_data['seasons']:
        context.user_data['seasons'][season_key] = []
    if update.message.video:
        context.user_data['seasons'][season_key].append(update.message.video.file_id)
        await update.message.reply_text(f"✅ Season {season_key}, Episode #{len(context.user_data['seasons'][season_key])} received.")
    return const.GET_SERIES_EPISODES

async def done_uploading(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    message, content_type = update.message, context.user_data.get('content_type')
    if not content_type:
        await message.reply_text("An error occurred. Please /admin again.", reply_markup=main_reply_keyboard())
        return ConversationHandler.END

    if content_type == "Movie":
        if not context.user_data.get('videos'):
            await message.reply_text("❌ You haven't added any videos!", reply_markup=done_uploading_reply_keyboard())
            return const.GET_CONTENT_VIDEOS
        movie_data = {"id": str(uuid.uuid4()), **context.user_data}
        db_handler.add_movie(movie_data)
        await message.reply_text(f"✅ Movie '{movie_data['name']}' added!", reply_markup=main_reply_keyboard())
    else:
        current_season, total_seasons = context.user_data.get('current_season', 1), context.user_data.get('season_total', 1)
        if not context.user_data.get('seasons', {}).get(str(current_season)):
            await message.reply_text(f"❌ You haven't added episodes for Season {current_season}!", reply_markup=done_uploading_reply_keyboard())
            return const.GET_SERIES_EPISODES
        if current_season < total_seasons:
            context.user_data['current_season'] += 1
            await message.reply_text(f"🎥 Season {current_season} done. Forward episodes for **Season {context.user_data['current_season']}**.", reply_markup=done_uploading_reply_keyboard(), parse_mode='Markdown')
            return const.GET_SERIES_EPISODES
        else:
            series_data = {"id": str(uuid.uuid4()), **context.user_data}
            db_handler.add_series(series_data)
            await message.reply_text(f"✅ Series '{series_data['name']}' added!", reply_markup=main_reply_keyboard())

    context.user_data.clear()
    return ConversationHandler.END

async def start_delete_content(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    is_movie = query.data == const.CALLBACK_ADMIN_DELETE_MOVIE
    content_list = db_handler.get_all_movies() if is_movie else db_handler.get_all_series()
    if not content_list:
        await query.edit_message_text(f"No {'movies' if is_movie else 'series'} to delete."); return ConversationHandler.END
    keyboard = [[InlineKeyboardButton(f"❌ {item['name']}", callback_data=f"{(const.CALLBACK_DELETE_MOVIE if is_movie else const.CALLBACK_DELETE_SERIES)}{item['id']}")] for item in content_list]
    keyboard.append([InlineKeyboardButton("🔙 Back to Admin Panel", callback_data=const.CALLBACK_ADMIN_CANCEL)])
    await query.edit_message_text(f"Select the {'movie' if is_movie else 'series'} to delete:", reply_markup=InlineKeyboardMarkup(keyboard))
    return const.CONFIRM_DELETE

async def confirm_delete(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    is_movie = query.data.startswith(const.CALLBACK_DELETE_MOVIE)
    content_id = query.data.replace(const.CALLBACK_DELETE_MOVIE if is_movie else const.CALLBACK_DELETE_SERIES, "")
    content = (db_handler.find_movie_by_id(content_id) if is_movie else db_handler.find_series_by_id(content_id))
    if content:
        (db_handler.delete_movie_by_id(content_id) if is_movie else db_handler.delete_series_by_id(content_id))
        await query.edit_message_text(f"✅ Successfully deleted '{content['name']}'.")
    else:
        await query.edit_message_text("❌ Content not found or already deleted.")
    await query.message.reply_text("Admin Panel:", reply_markup=keyboards.admin_panel_keyboard())
    return ConversationHandler.END

async def start_rename_content(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    is_movie = query.data == const.CALLBACK_ADMIN_RENAME_MOVIE
    context.user_data['is_movie'] = is_movie
    content_list = db_handler.get_all_movies() if is_movie else db_handler.get_all_series()
    if not content_list:
        await query.edit_message_text(f"No {'movies' if is_movie else 'series'} to rename."); return ConversationHandler.END
    keyboard = [[InlineKeyboardButton(f"✏️ {item['name']}", callback_data=f"{(const.CALLBACK_RENAME_MOVIE if is_movie else const.CALLBACK_RENAME_SERIES)}{item['id']}")] for item in content_list]
    keyboard.append([InlineKeyboardButton("🔙 Back to Admin Panel", callback_data=const.CALLBACK_ADMIN_CANCEL)])
    await query.edit_message_text(f"Select the {'movie' if is_movie else 'series'} to rename:", reply_markup=InlineKeyboardMarkup(keyboard))
    return const.SELECT_RENAME_ITEM

async def get_item_to_rename(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    is_movie = context.user_data['is_movie']
    content_id = query.data.replace(const.CALLBACK_RENAME_MOVIE if is_movie else const.CALLBACK_RENAME_SERIES, "")
    context.user_data['content_id'] = content_id
    content = db_handler.find_movie_by_id(content_id) if is_movie else db_handler.find_series_by_id(content_id)
    if not content:
        await query.edit_message_text("Content not found."); return ConversationHandler.END
    await query.edit_message_text(f"Current name: `{content['name']}`\n\nPlease send the new name.", parse_mode='Markdown', reply_markup=keyboards.cancel_keyboard())
    return const.GET_NEW_NAME

async def get_new_name_and_save(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    new_name, is_movie, content_id = update.message.text, context.user_data['is_movie'], context.user_data['content_id']
    all_content = db_handler.get_all_movies() if is_movie else db_handler.get_all_series()
    for item in all_content:
        if item['id'] == content_id:
            item['name'] = new_name; break
    (db_handler.save_data(db_handler.MOVIES_DB_PATH, all_content) if is_movie else db_handler.save_data(db_handler.SERIES_DB_PATH, all_content))
    await update.message.reply_text(f"✅ Successfully renamed to '{new_name}'.", reply_markup=main_reply_keyboard())
    context.user_data.clear()
    return ConversationHandler.END

# --- NEW: Add Premium User Flow ---
async def start_add_premium(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "Select a premium duration for the user:",
        reply_markup=keyboards.premium_duration_selection_keyboard()
    )
    return const.SELECT_PREMIUM_DURATION

async def select_premium_duration(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    duration_key = query.data.replace(const.CALLBACK_ADD_PREMIUM_DURATION, "")

    if duration_key not in const.DURATIONS:
        await query.edit_message_text("❌ Invalid duration selected.", reply_markup=keyboards.admin_panel_keyboard())
        return ConversationHandler.END

    context.user_data['premium_duration_key'] = duration_key
    await query.edit_message_text(
        f"You selected '{duration_key}' duration. Now, please send the **numeric User ID** of the user to grant premium access to.",
        reply_markup=keyboards.cancel_keyboard()
    )
    return const.GET_PREMIUM_USER_ID

async def get_premium_user_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user_id_str = update.message.text.strip()
    try:
        target_user_id = int(user_id_str)
    except ValueError:
        await update.message.reply_text("❌ Invalid User ID. Please send a numeric ID.", reply_markup=keyboards.cancel_keyboard())
        return const.GET_PREMIUM_USER_ID

    duration_key = context.user_data['premium_duration_key']
    duration_days = const.DURATIONS[duration_key]

    # Try to get the target user's details for a nicer message
    try:
        target_chat = await context.bot.get_chat(chat_id=target_user_id)
        target_username = target_chat.full_name or target_chat.title or f"User {target_user_id}"
    except Exception as e:
        logger.warning(f"Could not retrieve info for user {target_user_id}: {e}")
        target_username = f"User {target_user_id}" # Fallback if user info can't be fetched

    premium_info = db_premium.add_or_update_premium_user(
        user_id=target_user_id,
        username=target_username,
        duration_days=duration_days,
        service_type=duration_key
    )

    sub_date = datetime.fromisoformat(premium_info['subscription_date']).astimezone(timezone(timedelta(hours=6, minutes=30))) # Adjust to Myanmar time (UTC+6:30)
    expiry_date = datetime.fromisoformat(premium_info['expiry_date']).astimezone(timezone(timedelta(hours=6, minutes=30))) # Adjust to Myanmar time (UTC+6:30)

    # Format dates for display
    sub_date_str = sub_date.strftime("%d-%m-%Y")
    expiry_date_str = expiry_date.strftime("%d-%m-%Y : %I:%M:%S %p")

    # Send confirmation to admin
    admin_confirmation_text = (
        f"✅ Premium access granted!\n\n"
        f"User ID: `{target_user_id}`\n"
        f"User Name: {target_username}\n"
        f"Service Type: {duration_key}\n"
        f"Subscription Date: {sub_date_str}\n"
        f"Expiry Date: {expiry_date_str}"
    )
    await update.message.reply_text(admin_confirmation_text, parse_mode='Markdown', reply_markup=main_reply_keyboard())

    # Send notification to the activated user
    user_notification_text = (
        f"အောင်မြင်စွာ လက်ခံခဲ့ပြီ။\n"
        f"သုံးစွဲသူ အိုင်ဒီနံပါတ် - `{target_user_id}`\n"
        f"သုံးစွဲသူ အမည် - {target_username}\n"
        f"ဝန်ဆောင်မှု အမျိုးအစား - {duration_key}\n"
        f"ငွေပေးသွင်းသည့်နေ့ - {sub_date_str}\n"
        f"အသုံးပြုနိုင်သည့်ကာလ - {expiry_date_str} အထိ\n"
        f"လူကြီးမင်းရဲ့ သက်တမ်းတစ်လက်ကျန်ကို သိလိုပါက /myplan ရိုက်နှိပ်ပါ။\n"
        f"ကျွန်တော်တို့ Premium ဝန်ဆောင်မှုအား ရွေးချယ်ခြင်းအတွက် ကျေးဇူးတင်ပါသည်။"
    )
    try:
        await context.bot.send_message(
            chat_id=target_user_id,
            text=user_notification_text,
            parse_mode='Markdown',
            reply_markup=main_reply_keyboard()
        )
    except Exception as e:
        logger.error(f"Failed to notify premium user {target_user_id}: {e}")
        await update.message.reply_text(f"⚠️ Could not send notification to user {target_user_id}. They might have blocked the bot.")

    context.user_data.clear()
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    if update.callback_query:
        await update.callback_query.answer()
        # Edit the message where the inline keyboard was, if possible
        try:
            await update.callback_query.edit_message_text("Operation cancelled.", reply_markup=main_reply_keyboard()) # <--- MODIFIED HERE
        except Exception as e:
            logger.warning(f"Could not edit message on cancel via callback: {e}")
            await update.callback_query.message.reply_text("Operation cancelled.", reply_markup=main_reply_keyboard()) # Fallback
    else:
        await update.message.reply_text("Operation cancelled.", reply_markup=main_reply_keyboard()) # <--- MODIFIED HERE
    return ConversationHandler.END

admin_conversation_handler = ConversationHandler(
    entry_points=[CommandHandler("admin", admin_panel)],
    states={
        const.SELECTING_ACTION: [
            CallbackQueryHandler(start_add_content, pattern=f"^{const.CALLBACK_ADMIN_ADD_MOVIE}$|^{const.CALLBACK_ADMIN_ADD_SERIES}$"),
            CallbackQueryHandler(start_delete_content, pattern=f"^{const.CALLBACK_ADMIN_DELETE_MOVIE}$|^{const.CALLBACK_ADMIN_DELETE_SERIES}$"),
            CallbackQueryHandler(start_rename_content, pattern=f"^{const.CALLBACK_ADMIN_RENAME_MOVIE}$|^{const.CALLBACK_ADMIN_RENAME_SERIES}$"),
            CallbackQueryHandler(start_add_premium, pattern=f"^{const.CALLBACK_ADMIN_ADD_PREMIUM}$"), # NEW: Add premium entry
        ],
        const.GET_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_name)],
        const.GET_PHOTO: [MessageHandler(filters.PHOTO, get_photo)],
        const.GET_YEAR: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_year)],
        const.GET_CATEGORIES: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_categories)],
        const.GET_TIMER: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_timer)],
        const.GET_CONTENT_VIDEOS: [MessageHandler(filters.VIDEO, get_content_videos), MessageHandler(filters.Regex("^✅ Done Uploading$"), done_uploading)],
        const.GET_SERIES_SEASON_COUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_season_count)],
        const.GET_SERIES_EPISODES: [MessageHandler(filters.VIDEO, get_series_episodes), MessageHandler(filters.Regex("^✅ Done Uploading$"), done_uploading)],
        const.CONFIRM_DELETE: [CallbackQueryHandler(confirm_delete, pattern=f"^{const.CALLBACK_DELETE_MOVIE}|^({const.CALLBACK_DELETE_SERIES})"), CallbackQueryHandler(cancel, pattern=f"^{const.CALLBACK_ADMIN_CANCEL}$")],
        const.SELECT_RENAME_ITEM: [CallbackQueryHandler(get_item_to_rename, pattern=f"^{const.CALLBACK_RENAME_MOVIE}|^({const.CALLBACK_RENAME_SERIES})")],
        const.GET_NEW_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_new_name_and_save)],
        # --- NEW Premium States Handlers ---
        const.SELECT_PREMIUM_DURATION: [CallbackQueryHandler(select_premium_duration, pattern=f"^{const.CALLBACK_ADD_PREMIUM_DURATION}"), CallbackQueryHandler(cancel, pattern=f"^{const.CALLBACK_ADMIN_CANCEL}$")],
        const.GET_PREMIUM_USER_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_premium_user_id), CallbackQueryHandler(cancel, pattern=f"^{const.CALLBACK_ADMIN_CANCEL}$")],
    },
    fallbacks=[CallbackQueryHandler(cancel, pattern=f"^{const.CALLBACK_ADMIN_CANCEL}$"), CommandHandler("cancel", cancel)],
    per_message=False
)