# class_optionpopup_widget.py
from PyQt6.QtWidgets import (
    QListWidget,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QStyledItemDelegate, QStyle
from PyQt6.QtGui import QIcon, QPainter, QPalette
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QFileIconProvider
import os

from functional.class_icons import *
from models.class_style_provider import OptionStyle


class OptionPopup(QListWidget):

    optionSelected = pyqtSignal(str)

    def __init__(self, target_edit=None, parent=None):
        super().__init__(parent)
        self.icons = Icons()
        self.target_edit = target_edit

        self.setWindowFlags(
            Qt.WindowType.Popup
        )

        self.setFocusPolicy(
            Qt.FocusPolicy.StrongFocus
        )

    def set_target(self, target_edit):
        self.target_edit = target_edit

    def keyPressEvent(self, event):

        if event.key() in (
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
            Qt.Key.Key_Tab, 
            Qt.Key.Key_Space,
            Qt.Key.Key_Right,
            ):
            item = self.currentItem()

            if item:
                self.optionSelected.emit(item.text())

            event.accept()
            return

        if event.key() in (
            Qt.Key.Key_Escape,
            Qt.Key.Key_Delete, 
            ):
            self.hide()

            if self.target_edit:
                self.target_edit.setFocus()

            event.accept()
            return

        super().keyPressEvent(event)

    def mousePressEvent(self, event):
        item = self.itemAt(event.position().toPoint())

        if item:
            self.setCurrentItem(item)
            self.optionSelected.emit(item.text())

        super().mousePressEvent(event)


class OptionDelegate(QStyledItemDelegate):

    def __init__(self, style:OptionStyle=None, parent=None):
        super().__init__(parent)
        self.style = style or OptionStyle()

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)

        name = index.data()
        path = index.data(Qt.ItemDataRole.UserRole)

        if not path:
            return

        icon = self.style.icon(name, path)
        if icon:
            option.icon = icon

        tooltip = self.style.tooltip(name, path)
        if tooltip:
            option.toolTip = tooltip

        foreground = self.style.foreground(name, path)
        if foreground:
            option.palette.setColor(
                QPalette.ColorRole.Text, foreground
            )