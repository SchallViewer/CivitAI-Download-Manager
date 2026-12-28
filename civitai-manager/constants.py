from enum import Enum
from PyQt5.QtGui import QColor
from theme import TOKENS

class ModelType(Enum):
    CHECKPOINT = "Checkpoint"
    LORA = "LoRA"
    TEXTURE = "Texture"
    EMBEDDING = "Embedding"
    HYPERNET = "Hypernetwork"
    AESTHETIC = "Aesthetic Gradient"

BASE_MODEL_FILTER_OPTIONS = (
    ("SD 1.5", "SD 1.5"),
    ("Illustrious", "Illustrious"),
    ("SDXL", "SDXL 1.0"),
    ("Pony", "Pony"),
    ("NoobAI (NAI)", "NoobAI"),
)

class MainTag(Enum):
    CHARACTER = "Character"
    STYLE = "Style"
    CONCEPT = "Concept"
    REALISM = "Realism"
    ANIME = "Anime"
    FANTASY = "Fantasy"

# Civitai color palette
PRIMARY_COLOR = QColor(TOKENS.primary)
SECONDARY_COLOR = QColor("#03dac5")
BACKGROUND_COLOR = QColor(TOKENS.bg)
CARD_BACKGROUND = QColor(TOKENS.surface)
TEXT_COLOR = QColor(TOKENS.text)
SECONDARY_TEXT = QColor(TOKENS.text_secondary)
ACCENT_COLOR = QColor("#ff4081")  # Pink accent
BORDER_COLOR = QColor("#444")

API_BASE_URL = "https://civitai.com/api/v1"
MAX_CONCURRENT_DOWNLOADS = 3
SEARCH_FILTER_DEBOUNCE_MS = 800
