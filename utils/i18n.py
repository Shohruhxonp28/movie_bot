from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Dict

logger = logging.getLogger(__name__)

# Memory cache for translations
TRANSLATIONS: Dict[str, Dict[str, str]] = {}

def load_translations() -> None:
    """Load JSON translation files from the locales directory into memory."""
    global TRANSLATIONS
    locales_dir = Path(__file__).parent.parent / "locales"
    
    if not locales_dir.exists():
        logger.warning(f"Locales directory not found at {locales_dir}")
        return

    for file_path in locales_dir.glob("*.json"):
        lang_code = file_path.stem
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                TRANSLATIONS[lang_code] = json.load(f)
            logger.info(f"Loaded translations for '{lang_code}'")
        except Exception as e:
            logger.error(f"Failed to load translation file {file_path}: {e}")

def t(key: str, lang: str = "uz", **kwargs) -> str:
    """Get a localized string by key. Falls back to 'uz' and then the raw key."""
    lang_dict = TRANSLATIONS.get(lang, TRANSLATIONS.get("uz", {}))
    text = lang_dict.get(key)
    
    if text is None:
        # Fallback to current hardcoded dict if JSON wasn't loaded (safety)
        text = TRANSLATIONS.get("uz", {}).get(key, key)
        
    if kwargs:
        try:
            return text.format(**kwargs)
        except KeyError:
            pass # Return raw if kwargs are missing
    return text
