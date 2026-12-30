"""Centralized constants, tunable numbers, and color palette for BORDER LINES."""

from typing import Dict, Tuple

Color = Tuple[int, int, int]

# Window & display settings
GAME_TITLE: str = "BORDER LINES"
GAME_VERSION: str = "v.6"  # shown in the menu, to tell builds apart
GAME_SUBTITLE: str = "You have a fake passport. She has your photo."
GAME_URL: str = "https://mansurkrutoybillionaire07.itch.io/border-lines"
# Virtual layout size; the window itself can have any resolution
SCREEN_WIDTH: int = 1280
SCREEN_HEIGHT: int = 720
FPS: int = 60
RESOLUTIONS: Tuple[Tuple[int, int], ...] = ((1280, 720), (1600, 900), (1920, 1080), (2560, 1440))
DEFAULT_RESOLUTION: Tuple[int, int] = (1920, 1080)
WEB_RESOLUTION: Tuple[int, int] = (1600, 900)

# Campaign unlock rule
CONSUL_UNLOCK_TRAVELER_LEVELS: int = 0  # 0 = the officer campaign is open from the start
MAX_STRIKES_DEFAULT: int = 3

# Audio settings
AUDIO_SAMPLE_RATE: int = 22050
DEFAULT_SFX_VOLUME: float = 0.65
DEFAULT_MUSIC_VOLUME: float = 0.35

# Music: file names in data/music without .ogg
MENU_MUSIC: str = "departure_lounge"
OFFICER_MUSIC: str = "paperwork"
FUGITIVE_MUSIC: str = "night_layover"
LEVEL_MUSIC: Dict[int, str] = {
    1: "steppe_road",  # Almaty -> Seoul
    2: "world_map_piano",
    3: "night_layover",
    4: "old_europe_waltz",  # Berlin
    5: "world_map_piano",
    6: "night_layover",
    7: "old_europe_waltz",  # Paris
}

# Palette: navy passport cover, gold foil, warm paper
COLOR_BG_DARK: Color = (17, 29, 46)
COLOR_BG_MAIN: Color = (24, 40, 62)
COLOR_BG_PANEL: Color = (32, 52, 79)
COLOR_BG_PANEL_ALT: Color = (52, 77, 110)
COLOR_BG_CARD: Color = (250, 245, 233)
COLOR_BG_CARD_ALT: Color = (240, 231, 212)
COLOR_DESK_WOOD: Color = (110, 76, 52)
COLOR_DESK_MAT: Color = (37, 78, 82)

COLOR_TEXT_MAIN: Color = (245, 241, 231)
COLOR_TEXT_MUTED: Color = (172, 187, 206)
COLOR_TEXT_DARK: Color = (35, 42, 54)
COLOR_TEXT_INK: Color = (30, 46, 76)

COLOR_ACCENT_BLUE: Color = (56, 107, 160)
COLOR_ACCENT_GOLD: Color = (233, 193, 112)
COLOR_ACCENT_TEAL: Color = (44, 125, 124)
COLOR_ACCENT_ORANGE: Color = (222, 146, 88)
COLOR_ACCENT_PURPLE: Color = (92, 97, 156)

COLOR_SUCCESS: Color = (116, 201, 146)
COLOR_SUCCESS_DARK: Color = (43, 121, 88)
COLOR_WARNING: Color = (233, 193, 112)
COLOR_DANGER: Color = (214, 84, 76)
COLOR_DANGER_DARK: Color = (156, 60, 60)

# Brighter variants of the accents, readable as text on dark panels
COLOR_TEXT_BLUE: Color = (142, 190, 235)
COLOR_TEXT_TEAL: Color = (112, 205, 198)
COLOR_TEXT_VIOLET: Color = (180, 172, 236)
COLOR_TEXT_RED: Color = (244, 142, 130)

COLOR_BORDER: Color = (68, 96, 132)
COLOR_SHADOW: Color = (8, 16, 28)

# Document accent header colors
DOC_HEADER_COLORS: Dict[str, Color] = {
    "passport": (38, 72, 118),
    "visa": (150, 58, 62),
    "eta": (52, 108, 160),
    "e_visa": (98, 92, 164),
    "visa_form": (82, 98, 124),
    "interview": (112, 78, 142),
    "bank_statement": (50, 120, 88),
    "employment_letter": (146, 98, 50),
    "travel_insurance": (44, 125, 124),
    "hotel_booking": (178, 98, 58),
    "flight_booking": (176, 134, 54),
}

# Canonical denial reason codes used in the Rules Engine and Consul Campaign
REASON_VALID: str = "valid"
REASON_MISSING_DOC: str = "missing_doc"
REASON_EXPIRED: str = "expired"
REASON_INSUFFICIENT_VALIDITY: str = "insufficient_validity"
REASON_WRONG_NAME: str = "wrong_name"
REASON_WRONG_COUNTRY: str = "wrong_country"
REASON_MISSING_STAMP: str = "missing_stamp"
REASON_INSUFFICIENT_FUNDS: str = "insufficient_funds"
REASON_INSUFFICIENT_COVERAGE: str = "insufficient_coverage"
REASON_WRONG_AUTH: str = "wrong_auth"
REASON_MISSING_PREREQUISITE: str = "missing_prerequisite"
REASON_DEADLINE_PASSED: str = "deadline_passed"
REASON_OVER_BUDGET: str = "over_budget"

DENIAL_REASON_LABELS: Dict[str, str] = {
    REASON_EXPIRED: "Document Expired",
    REASON_INSUFFICIENT_VALIDITY: "Passport Validity Too Short",
    REASON_WRONG_NAME: "Name Mismatch / Forgery",
    REASON_WRONG_COUNTRY: "Issued for the Wrong Country",
    REASON_MISSING_STAMP: "Missing Official Stamp",
    REASON_INSUFFICIENT_FUNDS: "Insufficient Bank Balance",
    REASON_INSUFFICIENT_COVERAGE: "Insurance Coverage Too Low",
    REASON_WRONG_AUTH: "Wrong Authorization Type (e.g. ESTA instead of Visa)",
    REASON_MISSING_PREREQUISITE: "Missing Visa Prerequisite",
    REASON_MISSING_DOC: "Missing Required Document",
}

# Consul decision types
DECISION_APPROVE: str = "APPROVE"
DECISION_DENY: str = "DENY"
DECISION_REQUEST_DOC: str = "REQUEST_MISSING_DOCUMENT"
