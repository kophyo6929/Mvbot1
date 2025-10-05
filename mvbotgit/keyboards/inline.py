# keyboards/inline.py
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from database import db_handler, db_premium
from utils import constants as const
from typing import List, Dict, Any
import config # <--- ADD THIS LINE

def admin_panel_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("➕ Add Movie", callback_data=const.CALLBACK_ADMIN_ADD_MOVIE),
            InlineKeyboardButton("➕ Add Series", callback_data=const.CALLBACK_ADMIN_ADD_SERIES),
        ],
        [
            InlineKeyboardButton("❌ Delete Movie", callback_data=const.CALLBACK_ADMIN_DELETE_MOVIE),
            InlineKeyboardButton("❌ Delete Series", callback_data=const.CALLBACK_ADMIN_DELETE_SERIES),
        ],
        [
            InlineKeyboardButton("✏️ Rename Movie", callback_data=const.CALLBACK_ADMIN_RENAME_MOVIE),
            InlineKeyboardButton("✏️ Rename Series", callback_data=const.CALLBACK_ADMIN_RENAME_SERIES),
        ],
        [ # NEW: Admin Add Premium Button
            InlineKeyboardButton("⭐️ Add Premium User", callback_data=const.CALLBACK_ADMIN_ADD_PREMIUM)
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def premium_duration_selection_keyboard() -> InlineKeyboardMarkup:
    """Generates a keyboard for selecting premium durations."""
    keyboard = []
    # Display durations in 2 columns
    duration_keys = list(const.DURATIONS.keys())
    for i in range(0, len(duration_keys), 2):
        row_buttons = []
        for key in duration_keys[i:i+2]:
            display_text = key.replace("S", "s").replace("DAY", " Day").replace("MONTH", " Month").replace("YEAR", " Year").replace("MINUTE", " Minute")
            if "LIFETIME" in key: display_text = "Lifetime"
            row_buttons.append(InlineKeyboardButton(display_text, callback_data=f"{const.CALLBACK_ADD_PREMIUM_DURATION}{key}"))
        keyboard.append(row_buttons)
    
    keyboard.append([InlineKeyboardButton("🔙 Cancel", callback_data=const.CALLBACK_ADMIN_CANCEL)])
    return InlineKeyboardMarkup(keyboard)

def payment_options_keyboard() -> InlineKeyboardMarkup:
    """Keyboard for non-premium users to see payment details and contact admin."""
    keyboard = [
        [InlineKeyboardButton("✅ I Have Paid | ငွေပေးချေပြီးပါပြီ", url=f"https://t.me/{config.ADMIN_CONTACT_USERNAME.lstrip('@')}")]
        # Removed the direct "Send Payment Receipt" as it's better to guide them to admin chat.
        # The user will click the link, go to the admin, and can then send the receipt.
    ]
    return InlineKeyboardMarkup(keyboard)

def category_selection_keyboard(page: int = 0) -> InlineKeyboardMarkup:
    """Generates a paginated keyboard for browsing content by category."""
    categories = db_handler.get_all_unique_categories()
    if not categories:
        keyboard = [
            [InlineKeyboardButton("No categories available yet.", callback_data="no_op")],
            [InlineKeyboardButton("🔙 Back", callback_data="back_to_main_menu")]
        ]
        return InlineKeyboardMarkup(keyboard)

    per_page = 10
    start, end = page * per_page, (page + 1) * per_page
    paginated_categories = categories[start:end]

    keyboard = []
    # Create 2 columns
    for i in range(0, len(paginated_categories), 2):
        row = [
            InlineKeyboardButton(cat, callback_data=f"{const.CALLBACK_CATEGORY_SELECT}{cat}")
            for cat in paginated_categories[i:i+2]
        ]
        keyboard.append(row)
    
    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"{const.CALLBACK_CATEGORY_PAGE}{page-1}"))
    if end < len(categories):
        nav_buttons.append(InlineKeyboardButton("Next ➡️", callback_data=f"{const.CALLBACK_CATEGORY_PAGE}{page+1}"))
    if nav_buttons:
        keyboard.append(nav_buttons)

    keyboard.append([InlineKeyboardButton("🔙 Back", callback_data="back_to_main_menu")])
    return InlineKeyboardMarkup(keyboard)

def category_content_type_keyboard(category: str) -> InlineKeyboardMarkup:
    """Asks the user to choose between Movies or Series for a specific category."""
    keyboard = [
        [
            InlineKeyboardButton("🎬 Movies", callback_data=f"{const.CALLBACK_CATEGORY_CONTENT_TYPE}{category}_movies"),
            InlineKeyboardButton("📺 Series", callback_data=f"{const.CALLBACK_CATEGORY_CONTENT_TYPE}{category}_series"),
        ],
        [InlineKeyboardButton("🔙 Back to Category Selection", callback_data="browse_category_from_callback")]
    ]
    return InlineKeyboardMarkup(keyboard)

def year_selection_keyboard(page: int = 0) -> InlineKeyboardMarkup:
    years = db_handler.get_all_unique_years()
    if not years:
        keyboard = [
            [InlineKeyboardButton("No content available yet.", callback_data="no_op")],
            [InlineKeyboardButton("🔙 Back", callback_data="back_to_main_menu")]
        ]
        return InlineKeyboardMarkup(keyboard)

    per_page = 10
    start, end = page * per_page, (page + 1) * per_page
    paginated_years = years[start:end]
    keyboard = []
    for i in range(0, len(paginated_years), 2):
        row = [
            InlineKeyboardButton(str(year), callback_data=f"{const.CALLBACK_YEAR_SELECT}{year}")
            for year in paginated_years[i:i+2]
        ]
        keyboard.append(row)
    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"{const.CALLBACK_YEAR_PAGE}{page-1}"))
    if end < len(years):
        nav_buttons.append(InlineKeyboardButton("Next ➡️", callback_data=f"{const.CALLBACK_YEAR_PAGE}{page+1}"))
    if nav_buttons:
        keyboard.append(nav_buttons)
    keyboard.append([InlineKeyboardButton("🔙 Back", callback_data="back_to_main_menu")])
    return InlineKeyboardMarkup(keyboard)

def year_content_type_keyboard(year: int) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("🎬 Movies", callback_data=f"{const.CALLBACK_YEAR_CONTENT_TYPE}{year}_movies"),
            InlineKeyboardButton("📺 Series", callback_data=f"{const.CALLBACK_YEAR_CONTENT_TYPE}{year}_series"),
        ],
        [InlineKeyboardButton("🔙 Back to Year Selection", callback_data="browse_year_from_callback")]
    ]
    return InlineKeyboardMarkup(keyboard)

def movie_list_keyboard(movies: List[Dict[str, Any]], page: int = 0) -> InlineKeyboardMarkup:
    per_page = 10
    start, end = page * per_page, (page + 1) * per_page
    paginated_movies = movies[start:end]
    keyboard = [
        [InlineKeyboardButton(f"🎬 {movie['name']} ({movie['year']})", callback_data=f"{const.CALLBACK_MOVIE_SELECT}{movie['id']}")]
        for movie in paginated_movies
    ]
    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"{const.CALLBACK_MOVIE_PAGE}{page-1}"))
    if end < len(movies):
        nav_buttons.append(InlineKeyboardButton("Next ➡️", callback_data=f"{const.CALLBACK_MOVIE_PAGE}{page+1}"))
    if nav_buttons:
        keyboard.append(nav_buttons)
    keyboard.append([InlineKeyboardButton("🔙 Back", callback_data="back_to_main_menu")])
    return InlineKeyboardMarkup(keyboard)

def series_list_keyboard(series_list: List[Dict[str, Any]], page: int = 0) -> InlineKeyboardMarkup:
    per_page = 10
    start, end = page * per_page, (page + 1) * per_page
    paginated_series = series_list[start:end]
    keyboard = [
        [InlineKeyboardButton(f"📺 {series['name']} ({series['year']})", callback_data=f"{const.CALLBACK_SERIES_SELECT}{series['id']}")]
        for series in paginated_series
    ]
    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"{const.CALLBACK_SERIES_PAGE}{page-1}"))
    if end < len(series_list):
        nav_buttons.append(InlineKeyboardButton("Next ➡️", callback_data=f"{const.CALLBACK_SERIES_PAGE}{page+1}"))
    if nav_buttons:
        keyboard.append(nav_buttons)
    keyboard.append([InlineKeyboardButton("🔙 Back", callback_data="back_to_main_menu")])
    return InlineKeyboardMarkup(keyboard)
    
def series_season_keyboard(series: Dict[str, Any]) -> InlineKeyboardMarkup:
    keyboard = [
        [InlineKeyboardButton(f"Season {season_num}", callback_data=f"{const.CALLBACK_SEASON_SELECT}{series['id']}_{season_num}")]
        for season_num in sorted(series['seasons'].keys(), key=int)
    ]
    return InlineKeyboardMarkup(keyboard)

def get_file_again_keyboard(content_type: str, content_id: str) -> InlineKeyboardMarkup:
    callback_data = f"{const.CALLBACK_REGET_MOVIE}{content_id}" if content_type == 'movie' else f"{const.CALLBACK_REGET_SERIES}{content_id}"
    keyboard = [[InlineKeyboardButton("🔁 GET FILE AGAIN!", callback_data=callback_data)]]
    return InlineKeyboardMarkup(keyboard)

def cancel_keyboard() -> InlineKeyboardMarkup:
    keyboard = [[InlineKeyboardButton("🔙 Cancel", callback_data=const.CALLBACK_ADMIN_CANCEL)]]
    return InlineKeyboardMarkup(keyboard)