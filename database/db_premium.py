# database/db_premium.py

import json
import os
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional

# Define file path
DB_DIR = os.path.dirname(__file__)
PREMIUM_DB_PATH = os.path.join(DB_DIR, "premium_users_db.json")

# Ensure database file exists
def initialize_premium_db():
    if not os.path.exists(PREMIUM_DB_PATH):
        with open(PREMIUM_DB_PATH, 'w') as f:
            json.dump({}, f)

def load_premium_users() -> Dict[str, Any]:
    """Loads premium user data from a JSON file."""
    try:
        with open(PREMIUM_DB_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def save_premium_users(data: Dict[str, Any]):
    """Saves premium user data to a JSON file."""
    with open(PREMIUM_DB_PATH, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4)

def get_premium_user(user_id: int) -> Optional[Dict[str, Any]]:
    """Retrieves premium details for a specific user ID."""
    users = load_premium_users()
    return users.get(str(user_id))

def add_or_update_premium_user(
    user_id: int, 
    username: str, 
    duration_days: float, 
    service_type: str
) -> Dict[str, Any]:
    """
    Adds or updates a premium user's subscription.
    duration_days can be float for very short durations (e.g., 1/1440 for 1 minute).
    """
    users = load_premium_users()
    user_id_str = str(user_id)
    
    now = datetime.now(timezone.utc) # Use UTC for consistency
    expiry_date = now + timedelta(days=duration_days)

    users[user_id_str] = {
        "username": username,
        "subscription_date": now.isoformat(),
        "expiry_date": expiry_date.isoformat(),
        "service_type": service_type
    }
    save_premium_users(users)
    return users[user_id_str]

def is_premium_active(user_id: int) -> bool:
    """Checks if a user's premium subscription is currently active."""
    user_data = get_premium_user(user_id)
    if not user_data:
        return False
    
    expiry_str = user_data.get("expiry_date")
    if not expiry_str:
        return False
    
    try:
        expiry_dt = datetime.fromisoformat(expiry_str)
        return datetime.now(timezone.utc) < expiry_dt
    except ValueError:
        return False

# Initialize on import
initialize_premium_db()