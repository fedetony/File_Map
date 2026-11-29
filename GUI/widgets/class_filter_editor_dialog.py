# class_filter_editor_dialog.py

import sys
import re
import json
import logging

from dataclasses import dataclass
from typing import Any

from PyQt6 import QtCore, QtWidgets

from models.class_filter_data import FilterData

# Import your existing filter implementation.
from controllers.class_node_filter_manager import (
    NodeFilter,
    NodeFilterManager,
    FilterNode,
    AndNode,
    OrNode,
    FilterExpression,
    TreeFilterHelper,
)
# ============================================================
# LOGGING
# ============================================================

logger = logging.getLogger("TreeFilterWidget")


FILTER_TYPES = [
    "name",
    "name_contains",
    "name_startswith",
    "name_endswith",
    "name_regex",
    "path_contains",
    "path_regex",
    "extension",
    "hidden_folders",
    "size",
    "date",
    "type",
]

SIZE_OPERATORS = [
    "==",
    "!=",
    ">",
    ">=",
    "<",
    "<=",
]

DATE_FIELDS = [
    "dt_data_created",
    "dt_data_modified",
    "dt_file_created",
    "dt_file_modified",
    "dt_file_accessed",
]

# ============================================================
# FILTER TYPE DESCRIPTIONS
# ============================================================

FILTER_DESCRIPTIONS = {
    "name": "Filename contains text.",
    "name_contains": "Filename contains text.",
    "name_startswith": "Filename starts with text.",
    "name_endswith": "Filename ends with text.",
    "name_regex": "Filename matches a regular expression.",
    "path_contains": "File path contains text.",
    "path_regex": "File path matches a regular expression.",
    "extension": "File extension matches.",
    "hidden_folders": "Show or hide hidden files and folders.",
    "size": "Compare file size.",
    "date": "Compare a file or database date.",
    "type": "Node type: file or dir.",
}


# ============================================================
# FILTER EDITOR DATA
# ============================================================

@dataclass
class FilterDefinition:

    id: str
    name: str
    filter_type: str
    value: Any
    enabled: bool = True
    description: str = ""


# ============================================================
# EXPRESSION HISTORY ENTRY
# ============================================================

@dataclass
class ExpressionHistoryEntry:

    expression: str
    valid: bool = True
    message: str = ""

    
# ============================================================
# FILTER EDITOR DIALOG
# ============================================================

class FilterEditorDialog(QtWidgets.QDialog):
    """
    Dialog for creating and editing a TreeNode filter.

    The editor is independent of TreeFilterHelper.
    It returns a FilterDefinition that the main widget
    can use to create or update a NodeFilter.
    """

    def __init__(
        self,
        definition: FilterDefinition = None,
        parent=None,
    ):
        super().__init__(parent)

        self.definition = definition

        self.setWindowTitle(
            "Edit Filter" if definition else "Add Filter"
        )

        self.setMinimumWidth(440)

        self._build_ui()
        self._connect_signals()

        if definition:
            self._load_definition(definition)

        self._update_value_editor()

    # --------------------------------------------------------
    # UI
    # --------------------------------------------------------

    def _build_ui(self):

        layout = QtWidgets.QVBoxLayout(self)

        form = QtWidgets.QFormLayout()
        form.setSpacing(9)

        # ----------------------------------------------------
        # ID
        # ----------------------------------------------------

        self.id_edit = QtWidgets.QLineEdit()
        self.id_edit.setPlaceholderText("e.g. f1")

        form.addRow("Filter ID:", self.id_edit)

        # ----------------------------------------------------
        # Name
        # ----------------------------------------------------

        self.name_edit = QtWidgets.QLineEdit()
        self.name_edit.setPlaceholderText(
            "e.g. Filename contains hi"
        )

        form.addRow("Name:", self.name_edit)

        # ----------------------------------------------------
        # Type
        # ----------------------------------------------------

        self.type_combo = QtWidgets.QComboBox()
        self.type_combo.addItems(FILTER_TYPES)

        form.addRow("Filter type:", self.type_combo)

        # ----------------------------------------------------
        # Value editor container
        # ----------------------------------------------------

        self.value_container = QtWidgets.QWidget()
        self.value_layout = QtWidgets.QVBoxLayout(
            self.value_container
        )

        self.value_layout.setContentsMargins(0, 0, 0, 0)

        form.addRow("Value:", self.value_container)

        # ----------------------------------------------------
        # Description
        # ----------------------------------------------------

        self.description_edit = QtWidgets.QLineEdit()
        self.description_edit.setPlaceholderText(
            "Optional description"
        )

        form.addRow("Description:", self.description_edit)

        # ----------------------------------------------------
        # Enabled
        # ----------------------------------------------------

        self.enabled_check = QtWidgets.QCheckBox(
            "Filter enabled"
        )

        self.enabled_check.setChecked(True)

        form.addRow("", self.enabled_check)

        layout.addLayout(form)

        # ----------------------------------------------------
        # Help
        # ----------------------------------------------------

        self.help_label = QtWidgets.QLabel()
        self.help_label.setWordWrap(True)
        self.help_label.setStyleSheet(
            "color: palette(mid);"
        )

        layout.addWidget(self.help_label)

        # ----------------------------------------------------
        # Validation message
        # ----------------------------------------------------

        self.error_label = QtWidgets.QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet(
            "color: #d05050;"
        )

        layout.addWidget(self.error_label)

        # ----------------------------------------------------
        # Buttons
        # ----------------------------------------------------

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            |
            QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )

        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)

        layout.addWidget(buttons)

    # --------------------------------------------------------
    # Signals
    # --------------------------------------------------------

    def _connect_signals(self):

        self.type_combo.currentTextChanged.connect(
            self._update_value_editor
        )

    # --------------------------------------------------------
    # Load existing definition
    # --------------------------------------------------------

    def _load_definition(self, definition):

        self.id_edit.setText(definition.id)
        self.name_edit.setText(definition.name)

        index = self.type_combo.findText(
            definition.filter_type
        )

        if index >= 0:
            self.type_combo.setCurrentIndex(index)

        self.description_edit.setText(
            definition.description
        )

        self.enabled_check.setChecked(
            definition.enabled
        )

    # --------------------------------------------------------
    # VALUE EDITOR
    # --------------------------------------------------------

    def _clear_value_editor(self):

        while self.value_layout.count():

            item = self.value_layout.takeAt(0)

            widget = item.widget()

            if widget:
                widget.deleteLater()

    def _update_value_editor(self):

        self._clear_value_editor()

        filter_type = self.type_combo.currentText()

        value = (
            self.definition.value
            if self.definition
            and self.definition.filter_type == filter_type
            else None
        )

        self._value_widgets = {}

        # ----------------------------------------------------
        # NAME / PATH / REGEX / EXTENSION / TYPE
        # ----------------------------------------------------

        if filter_type in {
            "name",
            "name_contains",
            "name_startswith",
            "name_endswith",
            "name_regex",
            "path_contains",
            "path_regex",
            "extension",
            "type",
        }:

            edit = QtWidgets.QLineEdit()

            edit.setPlaceholderText(
                "Enter value..."
            )

            if isinstance(value, str):
                edit.setText(value)

            self.value_layout.addWidget(edit)

            self._value_widgets["value"] = edit

        # ----------------------------------------------------
        # HIDDEN
        # ----------------------------------------------------

        elif filter_type == "hidden_folders":

            check = QtWidgets.QCheckBox(
                "Show hidden files and folders"
            )

            check.setChecked(
                True if value is None else bool(value)
            )

            self.value_layout.addWidget(check)

            self._value_widgets["value"] = check

        # ----------------------------------------------------
        # SIZE
        # ----------------------------------------------------

        elif filter_type == "size":

            row = QtWidgets.QHBoxLayout()

            operator = QtWidgets.QComboBox()
            operator.addItems(SIZE_OPERATORS)

            number = QtWidgets.QDoubleSpinBox()
            number.setRange(0, 1e15)
            number.setDecimals(2)
            number.setSingleStep(1024)

            if isinstance(value, tuple):

                op, target = value

                index = operator.findText(op)

                if index >= 0:
                    operator.setCurrentIndex(index)

                try:
                    number.setValue(float(target))
                except (TypeError, ValueError):
                    pass

            elif value is not None:

                try:
                    number.setValue(float(value))
                except (TypeError, ValueError):
                    pass

            row.addWidget(operator)
            row.addWidget(number)

            self.value_layout.addLayout(row)

            self._value_widgets["operator"] = operator
            self._value_widgets["number"] = number

        # ----------------------------------------------------
        # DATE
        # ----------------------------------------------------

        elif filter_type == "date":

            field = QtWidgets.QComboBox()
            field.addItems(DATE_FIELDS)

            operator = QtWidgets.QComboBox()
            operator.addItems(SIZE_OPERATORS)

            date_edit = QtWidgets.QDateTimeEdit()

            date_edit.setCalendarPopup(True)

            date_edit.setDisplayFormat(
                "yyyy-MM-dd HH:mm:ss"
            )

            date_edit.setDateTime(
                QtCore.QDateTime.currentDateTime()
            )

            if isinstance(value, tuple) and len(value) == 3:

                field_value, op, target = value

                index = field.findText(field_value)

                if index >= 0:
                    field.setCurrentIndex(index)

                index = operator.findText(op)

                if index >= 0:
                    operator.setCurrentIndex(index)

                if hasattr(target, "isoformat"):

                    parsed = QtCore.QDateTime.fromString(
                        target.isoformat(),
                        QtCore.Qt.DateFormat.ISODate
                    )

                    if parsed.isValid():
                        date_edit.setDateTime(parsed)

                elif isinstance(target, str):

                    parsed = QtCore.QDateTime.fromString(
                        target,
                        QtCore.Qt.DateFormat.ISODate
                    )

                    if parsed.isValid():
                        date_edit.setDateTime(parsed)

            self.value_layout.addWidget(field)
            self.value_layout.addWidget(operator)
            self.value_layout.addWidget(date_edit)

            self._value_widgets["field"] = field
            self._value_widgets["operator"] = operator
            self._value_widgets["date"] = date_edit

        # ----------------------------------------------------
        # HELP TEXT
        # ----------------------------------------------------

        self.help_label.setText(
            FILTER_DESCRIPTIONS.get(
                filter_type,
                ""
            )
        )

    # --------------------------------------------------------
    # GET VALUE
    # --------------------------------------------------------

    def _get_value(self):

        filter_type = self.type_combo.currentText()

        widgets = self._value_widgets

        # ----------------------------------------------------
        # Text-based filters
        # ----------------------------------------------------

        if "value" in widgets:

            widget = widgets["value"]

            if isinstance(widget, QtWidgets.QCheckBox):
                return widget.isChecked()

            return widget.text().strip()

        # ----------------------------------------------------
        # Size
        # ----------------------------------------------------

        if filter_type == "size":

            return (
                widgets["operator"].currentText(),
                widgets["number"].value(),
            )

        # ----------------------------------------------------
        # Date
        # ----------------------------------------------------

        if filter_type == "date":

            date_value = (
                widgets["date"]
                .dateTime()
                .toPyDateTime()
            )

            return (
                widgets["field"].currentText(),
                widgets["operator"].currentText(),
                date_value,
            )

        return None

    # --------------------------------------------------------
    # VALIDATION
    # --------------------------------------------------------

    def _validate(self):

        filter_id = self.id_edit.text().strip()
        name = self.name_edit.text().strip()

        if not filter_id:

            return False, "Filter ID cannot be empty."

        if not re.fullmatch(
            r"[A-Za-z_][A-Za-z0-9_]*",
            filter_id
        ):

            return False, "Invalid filter ID."

        if not name:

            return False, "Filter name cannot be empty."

        filter_type = self.type_combo.currentText()

        value = self._get_value()

        if filter_type in {
            "name_regex",
            "path_regex",
        }:

            if value:

                try:
                    re.compile(str(value), re.IGNORECASE)

                except re.error as exc:

                    return False, f"Invalid regular expression: {exc}"

        if filter_type == "date":

            if value is None:
                return False, "Invalid date filter."

        return True, ""

    # --------------------------------------------------------
    # ACCEPT
    # --------------------------------------------------------

    def _accept(self):

        valid, message = self._validate()

        if not valid:

            self.error_label.setText(message)

            return

        self.error_label.clear()

        self.accept()

    # --------------------------------------------------------
    # RESULT
    # --------------------------------------------------------

    def get_definition(self) -> FilterDefinition:
        """
        Return the edited filter definition.
        """

        return FilterDefinition(

            id=self.id_edit.text().strip(),

            name=self.name_edit.text().strip(),

            filter_type=self.type_combo.currentText(),

            value=self._get_value(),

            enabled=self.enabled_check.isChecked(),

            description=self.description_edit.text().strip(),
        )



@dataclass
class FilterDefinition:
    """
    Configuration returned by FilterEditorDialog.
    """

    id: str
    name: str
    filter_type: str
    value: Any
    description: str = ""
    enabled: bool = True


class FilterEditorDialog(QtWidgets.QDialog):
    """
    Dialog for creating or editing a TreeNode filter.

    The dialog does not modify NodeFilterManager.
    It only collects and validates the filter configuration.
    """

    def __init__(
        self,
        filter_types: dict,
        parent=None,
        definition: FilterDefinition = None,
    ):
        super().__init__(parent)

        self.filter_types = filter_types
        self.definition = definition

        self.result_definition = None

        self.setWindowTitle(
            "Edit Filter" if definition else "Add Filter"
        )

        self.setMinimumWidth(420)

        self._build_ui()
        self._connect_signals()

        if definition:
            self._load_definition(definition)

        self._update_description()

    # ---------------------------------------------------------
    # UI
    # ---------------------------------------------------------

    def _build_ui(self):

        layout = QtWidgets.QVBoxLayout(self)

        form = QtWidgets.QFormLayout()

        self.id_edit = QtWidgets.QLineEdit()
        self.id_edit.setPlaceholderText("e.g. filename_images")

        self.name_edit = QtWidgets.QLineEdit()
        self.name_edit.setPlaceholderText("e.g. Image filenames")

        self.type_combo = QtWidgets.QComboBox()

        for filter_type in self.filter_types:
            self.type_combo.addItem(
                filter_type,
                filter_type,
            )

        self.value_edit = QtWidgets.QLineEdit()
        self.value_edit.setPlaceholderText("Filter value")

        form.addRow("Filter ID:", self.id_edit)
        form.addRow("Display name:", self.name_edit)
        form.addRow("Filter type:", self.type_combo)
        form.addRow("Value:", self.value_edit)

        layout.addLayout(form)

        self.description_label = QtWidgets.QLabel()
        self.description_label.setWordWrap(True)
        self.description_label.setStyleSheet(
            "color: palette(mid); padding: 5px;"
        )

        layout.addWidget(self.description_label)

        self.error_label = QtWidgets.QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet(
            "color: red; padding: 3px;"
        )

        layout.addWidget(self.error_label)

        # -----------------------------------------------------
        # Buttons
        # -----------------------------------------------------

        button_layout = QtWidgets.QHBoxLayout()

        button_layout.addStretch()

        self.cancel_button = QtWidgets.QPushButton("Cancel")
        self.ok_button = QtWidgets.QPushButton("OK")

        self.ok_button.setDefault(True)

        button_layout.addWidget(self.cancel_button)
        button_layout.addWidget(self.ok_button)

        layout.addLayout(button_layout)

    # ---------------------------------------------------------
    # Signals
    # ---------------------------------------------------------

    def _connect_signals(self):

        self.type_combo.currentIndexChanged.connect(
            self._update_description
        )

        self.ok_button.clicked.connect(self._accept)
        self.cancel_button.clicked.connect(self.reject)

    # ---------------------------------------------------------
    # Load
    # ---------------------------------------------------------

    def _load_definition(self, definition):

        self.id_edit.setText(definition.id)
        self.name_edit.setText(definition.name)

        index = self.type_combo.findData(
            definition.filter_type
        )

        if index >= 0:
            self.type_combo.setCurrentIndex(index)

        self.value_edit.setText(
            str(definition.value)
            if definition.value is not None
            else ""
        )

    # ---------------------------------------------------------
    # Description
    # ---------------------------------------------------------

    def _update_description(self):

        filter_type = self.type_combo.currentData()

        if not filter_type:
            self.description_label.setText("")
            return

        descriptions = {
            "name": "Find nodes whose names contain the given text.",
            "name_contains": "Find nodes whose names contain the given text.",
            "name_startswith": "Find nodes whose names start with the given text.",
            "name_endswith": "Find nodes whose names end with the given text.",
            "name_regex": "Match node names using a regular expression.",
            "path_contains": "Find nodes whose paths contain the given text.",
            "path_regex": "Match node paths using a regular expression.",
            "extension": "Match one or more file extensions.",
            "hidden_folders": "Control visibility of hidden folders.",
            "size": "Compare file sizes using a numeric operator.",
            "date": "Compare a node date against a specified date.",
            "type": "Match node types, such as file or dir.",
        }

        self.description_label.setText(
            descriptions.get(
                filter_type,
                "Custom TreeNode filter."
            )
        )

    # ---------------------------------------------------------
    # Validation
    # ---------------------------------------------------------

    def _validate(self):

        filter_id = self.id_edit.text().strip()
        name = self.name_edit.text().strip()
        filter_type = self.type_combo.currentData()
        value = self.value_edit.text().strip()

        if not filter_id:
            return False, "Filter ID cannot be empty."

        if not name:
            return False, "Display name cannot be empty."

        if not filter_type:
            return False, "Select a filter type."

        return True, ""

    # ---------------------------------------------------------
    # Accept
    # ---------------------------------------------------------

    def _accept(self):

        valid, message = self._validate()

        if not valid:
            self.error_label.setText(message)
            return

        self.error_label.clear()

        self.result_definition = FilterDefinition(
            id=self.id_edit.text().strip(),
            name=self.name_edit.text().strip(),
            filter_type=self.type_combo.currentData(),
            value=self.value_edit.text().strip(),
        )

        self.accept()

    # ---------------------------------------------------------
    # Public API
    # ---------------------------------------------------------

    def get_definition(self) -> FilterDefinition | None:

        if self.result() != QtWidgets.QDialog.DialogCode.Accepted:
            return None

        return self.result_definition
