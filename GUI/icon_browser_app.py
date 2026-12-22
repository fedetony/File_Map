
import pprint

from pathlib import Path

from PyQt6 import QtGui, QtWidgets, QtCore
from PyQt6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QLabel,
    QMenu,
    QInputDialog,
    QColorDialog,
    QPushButton,
    QComboBox,
)

from PyQt6.QtGui import (
    QIcon,
    QGuiApplication,
    QColor,
)

from PyQt6.QtCore import QSize, Qt

from functional.class_icons import (
    ICON_MAP,
    ICON_ALIASES_MAP,
    HEROICONS,
    Icons,
)


# --------------------------------------------------
# Resource collection
# --------------------------------------------------

ALL_ICON_MAP = {}

for name, path in ICON_ALIASES_MAP.items():
    resource = path[0] if isinstance(path, tuple) else path
    ALL_ICON_MAP[name] = (resource, "alias")

for name, path in HEROICONS.items():
    ALL_ICON_MAP.setdefault(name, (path, "hero"))

for name, path in ICON_MAP.items():
    ALL_ICON_MAP.setdefault(name, (path, "original"))


ALIAS_FILE = (
    Path(__file__).resolve().parent
    / "functional"
    / "icon_aliases_map.py"
)

from PyQt6.QtWidgets import QMessageBox

class IconBrowser(QWidget):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Icon Browser")
        self.resize(1250, 850)

        layout = QVBoxLayout(self)

        self.filter = QLineEdit()
        self.filter.setPlaceholderText(
            "Search icon, filename or resource..."
        )

        self.info = QLabel(
            "Double-click: Assign alias | Right-click: Copy alias definition"
        )

        self.list = QListWidget()
        self.list.setViewMode(QListWidget.ViewMode.IconMode)
        self.list.setIconSize(QSize(64, 64))
        self.list.setGridSize(QSize(155, 125))
        self.list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.list.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )

        # Preview area
        preview_layout = QHBoxLayout()

        self.preview = QLabel("Preview")
        self.preview.setFixedSize(90, 90)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.no_tint = QtWidgets.QCheckBox("No tint")
        self.no_tint.setChecked(True)

        self.color = ColorEditor("red")
        self.preview_button = QPushButton("Preview tint")

        preview_layout.addWidget(self.preview)
        preview_layout.addWidget(self.no_tint)
        preview_layout.addWidget(self.color)
        preview_layout.addWidget(self.preview_button)

        self.color.colorChanged.connect(self.update_preview)
        self.no_tint.toggled.connect(self.update_preview)
        
        layout.addWidget(self.filter)
        layout.addWidget(self.info)
        layout.addLayout(preview_layout)
        layout.addWidget(self.list)

        self.filter.textChanged.connect(self.populate)

        self.list.itemDoubleClicked.connect(self.assign_alias)
        self.list.customContextMenuRequested.connect(
            self.show_context_menu
        )
        self.list.currentItemChanged.connect(
            self.update_preview
        )

        self.preview_button.clicked.connect(
            self.update_preview
        )

        self.populate()

    # --------------------------------------------------
    # Populate icons
    # --------------------------------------------------

    def populate(self):

        self.list.clear()

        search_text = self.filter.text().lower().strip()

        for icon_id, (resource, source) in ALL_ICON_MAP.items():

            filename = resource.split("/")[-1]

            search = f"{icon_id} {filename} {resource} {source}".lower()

            if search_text and search_text not in search:
                continue

            item = QListWidgetItem()

            item.setIcon(QIcon(resource))
            item.setText(
                f"{icon_id}\n{filename}\n[{source}]"
            )

            item.setData(Qt.ItemDataRole.UserRole, icon_id)
            item.setData(Qt.ItemDataRole.UserRole + 1, resource)
            item.setData(Qt.ItemDataRole.UserRole + 2, source)

            self.list.addItem(item)

    # --------------------------------------------------
    # Alias assignment
    # --------------------------------------------------
    def assign_alias(self, item):
        resource = item.data(Qt.ItemDataRole.UserRole + 1)
        alias, accepted = QInputDialog.getText(
            self,
            "Assign icon",
            "Alias name:",
        )

        if not accepted or not alias.strip():
            return

        alias = alias.strip()

        if self.no_tint.isChecked():
            value = resource
        else:
            color = self.color.color().name(
                QColor.NameFormat.HexRgb
            )
            value = (resource, color)

        if alias in ICON_ALIASES_MAP:

            reply = QMessageBox.question(
                self,
                "Overwrite alias?",
                f"Alias '{alias}' already exists.\n"
                f"Replace it?",
                QMessageBox.StandardButton.Yes |
                QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )

            if reply != QMessageBox.StandardButton.Yes:
                return

        ICON_ALIASES_MAP[alias] = value

        self.save_aliases()

        Icons.clear_cache()

        self.info.setText(
            f"Assigned '{alias}' -> {value}"
        )

        self.populate()

    # --------------------------------------------------
    # Save Python dictionary
    # --------------------------------------------------

    def save_aliases(self):

        content = (
            "# Automatically updated by Icon Browser\n\n"
            "ICON_ALIASES_MAP = "
            + pprint.pformat(
                ICON_ALIASES_MAP,
                sort_dicts=False,
                width=100,
            )
            + "\n"
        )

        ALIAS_FILE.write_text(
            content,
            encoding="utf-8",
        )

    # --------------------------------------------------
    # Right-click context menu
    # --------------------------------------------------

    def show_context_menu(self, pos):

        item = self.list.itemAt(pos)

        if not item:
            return

        icon_id = item.data(Qt.ItemDataRole.UserRole)
        resource = item.data(Qt.ItemDataRole.UserRole + 1)

        menu = QMenu(self)

        copy_name = menu.addAction("Copy resource name")
        copy_path = menu.addAction("Copy resource path")
        menu.addSeparator()

        copy_string = menu.addAction(
            "Copy alias definition (no tint)"
        )

        copy_tuple = menu.addAction(
            "Copy alias definition (with tint)"
        )

        menu.addSeparator()

        assign = menu.addAction("Assign to alias...")

        action = menu.exec(
            self.list.mapToGlobal(pos)
        )

        if action == copy_name:
            QGuiApplication.clipboard().setText(icon_id)

        elif action == copy_path:
            QGuiApplication.clipboard().setText(resource)

        elif action == copy_string:
            text = f'"{icon_id}": "{resource}",'
            QGuiApplication.clipboard().setText(text)

        elif action == copy_tuple:
            if self.no_tint.isChecked():
                text = f'"{icon_id}": "{resource}",'
            else:
                color = self.color.color().name(
                    QColor.NameFormat.HexRgb
                )
                text = (
                    f'"{icon_id}": ("{resource}", "{color}"),'
                )

            QGuiApplication.clipboard().setText(text)

        elif action == assign:
            self.assign_alias(item)

        self.info.setText(
            f"Selected: {icon_id}"
        )

    # --------------------------------------------------
    # Tint preview
    # --------------------------------------------------
    def update_preview(self, *args):

        item = self.list.currentItem()
        if not item:
            return

        resource = item.data(Qt.ItemDataRole.UserRole + 1)

        if self.no_tint.isChecked():
            icon = QIcon(resource)
        else:
            icon = Icons._tint_icon(
                QIcon(resource),
                self.color.color(),
            )

        self.preview.setPixmap(icon.pixmap(72, 72))

class ColorEditor(QtWidgets.QPushButton):
    colorChanged = QtCore.pyqtSignal(QtGui.QColor)

    def __init__(self, color=None, parent=None):
        super().__init__(parent)

        self._color = (
            QtGui.QColor(color)
            if color else QtGui.QColor("white")
        )

        self.setMaximumWidth(80)
        self.update_style()
        self.clicked.connect(self.pick_color)

    def update_style(self):
        self.setStyleSheet(
            f"background-color: "
            f"{self._color.name(QtGui.QColor.NameFormat.HexRgb)};"
        )

    def pick_color(self):
        dlg = QtWidgets.QColorDialog(self._color, self)

        dlg.setOption(
            QtWidgets.QColorDialog.ColorDialogOption.ShowAlphaChannel,
            True,
        )

        new = dlg.getColor()

        if new.isValid():
            self.setColor(new)
            self.colorChanged.emit(new)

    def color(self):
        return self._color

    def setColor(self, color):
        self._color = QtGui.QColor(color)
        self.update_style()

if __name__ == "__main__":

    import sys

    app = QApplication(sys.argv)

    window = IconBrowser()
    window.show()

    sys.exit(app.exec())
