"""Persisted user preferences (currently just the colour theme)."""
import logging

import config
from database import settings_db
from services.exceptions import DatabaseError, ValidationError

logger = logging.getLogger(__name__)


class SettingsService:
    def get_theme(self) -> str:
        """Saved theme name; falls back to the default if missing or unreadable."""
        try:
            saved = settings_db.get_setting(config.THEME_SETTING_KEY, config.DEFAULT_THEME)
        except DatabaseError:
            logger.exception("Could not read the saved theme; using the default.")
            return config.DEFAULT_THEME
        return saved if saved in config.THEME_NAMES else config.DEFAULT_THEME

    def set_theme(self, name) -> None:
        if name not in config.THEME_NAMES:
            raise ValidationError(f"Theme must be one of: {', '.join(config.THEME_NAMES)}.")
        settings_db.set_setting(config.THEME_SETTING_KEY, name)
