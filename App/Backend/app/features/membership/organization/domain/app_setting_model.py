"""AppSetting model — a small, platform-level key/value settings table.

Lives in the shared schema (not per-org): settings here are global, not
scoped to any organization. Currently backs the demo-org feature toggle
(AT-152); designed to hold future platform-level flags too, not
special-cased to just this one key.
"""

from app import Base, db


class AppSetting(Base):
    """A single global key/value setting row.

    Attributes:
        key: The setting's unique name (primary key).
        value: The setting's value, stored as a string. Boolean settings
            are stored as the literal strings ``"true"``/``"false"`` — see
            ``get_bool``/``set_bool``.
    """

    __tablename__ = "app_settings"

    key = db.Column(db.String(100), primary_key=True)
    value = db.Column(db.String(500), nullable=False)

    @classmethod
    def get_bool(cls, key: str, default: bool) -> bool:
        """Get a setting's value as a bool, falling back to a default if unset.

        Args:
            key: The setting's key.
            default: The value to return if no row exists for ``key``.

        Returns:
            The setting's value as a bool, or ``default`` if unset.
        """
        setting = db.session.get(cls, key)
        if setting is None:
            return default
        return bool(setting.value.lower() == "true")

    @classmethod
    def set_bool(cls, key: str, value: bool) -> "AppSetting":
        """Set a boolean setting's value, creating the row if it doesn't exist.

        Args:
            key: The setting's key.
            value: The boolean value to persist.

        Returns:
            The created or updated AppSetting row.
        """
        setting = db.session.get(cls, key)
        if setting is None:
            setting = cls(key=key, value=str(value).lower())
            db.session.add(setting)
        else:
            setting.value = str(value).lower()
        db.session.commit()
        return setting

    @classmethod
    def get_int(cls, key: str, default: int) -> int:
        """Get a setting's value as an int, falling back to a default if unset.

        Args:
            key: The setting's key.
            default: The value to return if no row exists for ``key``.

        Returns:
            The setting's value as an int, or ``default`` if unset.
        """
        setting = db.session.get(cls, key)
        if setting is None:
            return default
        return int(setting.value)

    @classmethod
    def set_int(cls, key: str, value: int) -> "AppSetting":
        """Set an integer setting's value, creating the row if it doesn't exist.

        Args:
            key: The setting's key.
            value: The integer value to persist.

        Returns:
            The created or updated AppSetting row.
        """
        setting = db.session.get(cls, key)
        if setting is None:
            setting = cls(key=key, value=str(value))
            db.session.add(setting)
        else:
            setting.value = str(value)
        db.session.commit()
        return setting

    def __repr__(self):
        """Return string representation of the setting."""
        return f"<AppSetting {self.key}={self.value}>"
