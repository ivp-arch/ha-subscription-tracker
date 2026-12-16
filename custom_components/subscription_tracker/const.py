"""Constants for the Subscription Tracker integration."""
from __future__ import annotations

DOMAIN = "subscription_tracker"

# --- Configuration fields ------------------------------------------------
CONF_SERVICE = "service"
CONF_CUSTOM_NAME = "custom_name"
CONF_CUSTOM_ICON = "custom_icon"
CONF_CATEGORY = "category"
CONF_PLAN = "plan"
CONF_COST = "cost"
CONF_CURRENCY = "currency"
CONF_BILLING_CYCLE = "billing_cycle"
CONF_RENEWAL_DATE = "renewal_date"
CONF_SHARED_COUNT = "shared_count"
CONF_COST_IS_MY_SHARE = "cost_is_my_share"
CONF_PAYMENT_NOTE = "payment_note"
CONF_SUBSCRIBED_SINCE = "subscribed_since"
# Options form switch for "subscribed since", never stored (a date selector cannot be cleared).
CONF_HAS_SUBSCRIBED_SINCE = "has_subscribed_since"
CONF_PAUSED = "paused"
CONF_END_DATE = "end_date"
CONF_CANCELLED = "cancelled"
# Scheduled price change (stored in entry.data until it is applied on its date).
# CONF_SCHEDULED is only a form switch, never stored.
CONF_SCHEDULED = "scheduled"
CONF_SCHEDULED_COST = "scheduled_cost"
CONF_SCHEDULED_FROM = "scheduled_from"
CONF_SCHEDULED_PLAN = "scheduled_plan"
SCHEDULED_KEYS = (CONF_SCHEDULED_COST, CONF_SCHEDULED_FROM, CONF_SCHEDULED_PLAN)
CONF_NOTES = "notes"
CONF_EXPIRING_SOON_DAYS = "expiring_soon_days"

# Internal key (options) for the price history: list of {date, price}
CONF_PRICE_HISTORY = "price_history"

# "Hub" entry: owns the summary sensor and the budget threshold.
CONF_HUB = "hub"
CONF_BUDGET = "budget"
HUB_UNIQUE_ID = "hub"
HUB_TITLE = "Subscription summary"

# Attribute contract version (see docs/attributes-contract.md).
CONTRACT_VERSION = 1

# Renewal timeline window in the summary (days).
UPCOMING_DAYS = 30

# Internal signal: recompute the summary.
SIGNAL_SUMMARY_UPDATE = f"{DOMAIN}_summary_update"

# Bundled Lovelace card (www/), served by the integration and registered as a
# dashboard resource.
CARD_FILENAME = "subscription-tracker-card.js"
CARD_URL_PATH = f"/{DOMAIN}/{CARD_FILENAME}"
ISSUE_LEGACY_CARD = "legacy_card_resource"

# Monthly totals of the summary, kept in their own file under .storage
HISTORY_STORE_KEY = f"{DOMAIN}.monthly_history"
HISTORY_STORE_VERSION = 1
HISTORY_KEEP_MONTHS = 24
HISTORY_EXPOSED_MONTHS = 12

CUSTOM_SERVICE_KEY = "other"

# --- Billing cycles -------------------------------------------------------
BILLING_CYCLE_MONTHLY = "monthly"
BILLING_CYCLE_QUARTERLY = "quarterly"
BILLING_CYCLE_SEMIANNUAL = "semiannual"
BILLING_CYCLE_YEARLY = "yearly"

BILLING_CYCLES = [
    BILLING_CYCLE_MONTHLY,
    BILLING_CYCLE_QUARTERLY,
    BILLING_CYCLE_SEMIANNUAL,
    BILLING_CYCLE_YEARLY,
]

# Months per cycle, used to normalize the monthly cost
BILLING_CYCLE_MONTHS = {
    BILLING_CYCLE_MONTHLY: 1,
    BILLING_CYCLE_QUARTERLY: 3,
    BILLING_CYCLE_SEMIANNUAL: 6,
    BILLING_CYCLE_YEARLY: 12,
}

CURRENCIES = ["EUR", "USD", "GBP"]

DEFAULT_EXPIRING_SOON_DAYS = 7

# --- Statuses -------------------------------------------------------------
STATUS_ACTIVE = "active"
STATUS_EXPIRING_SOON = "expiring_soon"
STATUS_EXPIRED = "expired"
STATUS_PAUSED = "paused"
STATUS_CANCELLED = "cancelled"
STATUS_ENDED = "ended"

# --- Categories -----------------------------------------------------------
CATEGORY_VIDEO = "video"
CATEGORY_AUDIO = "audio"
CATEGORY_OTHER = "other"

CATEGORIES = [CATEGORY_VIDEO, CATEGORY_AUDIO, CATEGORY_OTHER]

# --- Custom service -------------------------------------------------------
SERVICE_ADD_PRICE_HISTORY = "add_price_history"
ATTR_PRICE = "price"
ATTR_DATE = "date"

# --- Known pre-mapped services --------------------------------------------
# display name, mdi icon, identifying color, default category.
KNOWN_SERVICES: dict[str, dict[str, str]] = {
    "netflix": {"name": "Netflix", "icon": "mdi:movie-open-play", "color": "#A32D2D", "category": CATEGORY_VIDEO},
    "prime_video": {"name": "Prime Video", "icon": "mdi:video-outline", "color": "#185FA5", "category": CATEGORY_VIDEO},
    "disney_plus": {"name": "Disney+", "icon": "mdi:castle", "color": "#185FA5", "category": CATEGORY_VIDEO},
    "paramount_plus": {"name": "Paramount+", "icon": "mdi:play-box-outline", "color": "#378ADD", "category": CATEGORY_VIDEO},
    "crunchyroll": {"name": "Crunchyroll", "icon": "mdi:animation-play", "color": "#BA7517", "category": CATEGORY_VIDEO},
    "hbo_max": {"name": "HBO Max", "icon": "mdi:play-network", "color": "#534AB7", "category": CATEGORY_VIDEO},
    "now_tv": {"name": "NOW TV", "icon": "mdi:television", "color": "#0F6E56", "category": CATEGORY_VIDEO},
    "chili": {"name": "Chili", "icon": "mdi:movie-open", "color": "#D85A30", "category": CATEGORY_VIDEO},
    "apple_tv_plus": {"name": "Apple TV+", "icon": "mdi:television-play", "color": "#5F5E5A", "category": CATEGORY_VIDEO},
    "dazn": {"name": "DAZN", "icon": "mdi:soccer", "color": "#854F0B", "category": CATEGORY_VIDEO},
    "raiplay": {"name": "RaiPlay+", "icon": "mdi:television-classic", "color": "#185FA5", "category": CATEGORY_VIDEO},
    "mediaset_infinity": {"name": "Mediaset Infinity+", "icon": "mdi:television-play", "color": "#993C1D", "category": CATEGORY_VIDEO},
    "timvision": {"name": "TIMvision", "icon": "mdi:television", "color": "#993556", "category": CATEGORY_VIDEO},
    "sky_now": {"name": "Sky", "icon": "mdi:satellite-variant", "color": "#0C447C", "category": CATEGORY_VIDEO},
    "discovery_plus": {"name": "Discovery+", "icon": "mdi:compass-outline", "color": "#3B6D11", "category": CATEGORY_VIDEO},
    "spotify": {"name": "Spotify", "icon": "mdi:music-note", "color": "#0F6E56", "category": CATEGORY_AUDIO},
    "apple_music": {"name": "Apple Music", "icon": "mdi:music-circle-outline", "color": "#993556", "category": CATEGORY_AUDIO},
    "amazon_music": {"name": "Amazon Music Unlimited", "icon": "mdi:headphones", "color": "#185FA5", "category": CATEGORY_AUDIO},
    "youtube_music": {"name": "YouTube Music/Premium", "icon": "mdi:music-box-outline", "color": "#A32D2D", "category": CATEGORY_AUDIO},
    "tidal": {"name": "Tidal", "icon": "mdi:water-outline", "color": "#2C2C2A", "category": CATEGORY_AUDIO},
    "audible": {"name": "Audible", "icon": "mdi:book-music-outline", "color": "#854F0B", "category": CATEGORY_AUDIO},
    CUSTOM_SERVICE_KEY: {"name": "Altro (personalizzato)", "icon": "mdi:credit-card-outline", "color": "#5F5E5A", "category": CATEGORY_OTHER},
}
