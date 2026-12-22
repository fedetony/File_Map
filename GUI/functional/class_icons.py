# class_icons.py

from PyQt6.QtGui import QIcon, QColor, QPixmap, QPainter
from PyQt6 import QtCore

import resources
import functional.resources_heroicons

from functional.heroicons_map import HEROICONS
from functional.icon_map import ICON_MAP
from functional.icon_aliases_map import ICON_ALIASES_MAP


DEFAULT_ICON_NAME = next(iter(ICON_MAP))


class Icons:
    _aliases = ICON_ALIASES_MAP
    _hero_paths = HEROICONS
    _icon_paths = ICON_MAP

    _cache = {}

    @classmethod
    def _resolve(cls, name):
        """Resolve icon path and optional tint."""

        if name in cls._aliases:
            value = cls._aliases[name]

            if isinstance(value, tuple):
                return value[0], value[1]

            return value, None

        if name in cls._hero_paths:
            return cls._hero_paths[name], None

        if name in cls._icon_paths:
            return cls._icon_paths[name], None

        return cls._icon_paths[DEFAULT_ICON_NAME], None

    @classmethod
    def icon(cls, name: str, color=None) -> QIcon:

        path, alias_color = cls._resolve(name)

        # Explicit color overrides alias tint
        color = color if color is not None else alias_color

        if color is not None:
            color = QColor(color)

            if not color.isValid():
                color = None

        color_key = color.name(QColor.NameFormat.HexArgb) if color else None

        cache_key = (path, color_key)

        if cache_key not in cls._cache:

            icon = QIcon(path)

            if color is not None:
                icon = cls._tint_icon(icon, color)

            cls._cache[cache_key] = icon

        return cls._cache[cache_key]

    @staticmethod
    def _tint_icon(icon: QIcon, color: QColor) -> QIcon:

        tinted_icon = QIcon()

        # Multiple sizes for better DPI/size support
        for size in (16, 24, 32, 48, 64, 128):

            pixmap = icon.pixmap(size, size)

            if pixmap.isNull():
                continue

            tinted = QPixmap(pixmap.size())
            tinted.fill(QtCore.Qt.GlobalColor.transparent)

            painter = QPainter(tinted)
            painter.drawPixmap(0, 0, pixmap)

            painter.setCompositionMode(
                QPainter.CompositionMode.CompositionMode_SourceIn
            )

            painter.fillRect(tinted.rect(), color)
            painter.end()

            tinted_icon.addPixmap(tinted)

        return tinted_icon

    @classmethod
    def resource(cls, name: str):
        path, _ = cls._resolve(name)
        return path

    @classmethod
    def clear_cache(cls):
        cls._cache.clear()
