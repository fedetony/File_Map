# class_filter_editor_dialog.py

import sys
import re
import json
import logging
from datetime import datetime
import fnmatch
import operator

from dataclasses import dataclass
from typing import Any

from PyQt6 import QtCore, QtWidgets

from models.class_filter_data import *
from class_file_manipulate import FileManipulate
FM=FileManipulate()
get_size_str_formatted=FM.get_size_str_formatted

from class_sql_search_query import (
    SQLSearchGenerator, 
    ALLOWED_OPERATIONS,
    ALLOWED_DICT,
    ALLOWED_OPERATORS_DICT,
    )
SQLG=SQLSearchGenerator()

to_bytes=SQLG.to_bytes

NODE_FIELD_NAMES=[
            "name",
            "i_am",
            "path",
            "size",
            "itempath",
            "info.filepath",
            "info.filename",
            "info.md5",
            "info.size",
            "info.dt_file_created",
            "info.dt_file_accessed",
            "info.dt_file_modified",
            "db",
            "map",
            "mount",
            "serial",
            "quantity",
            "id",
            "db_id",
        ]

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


# ============================================================
# EXPRESSION HISTORY ENTRY
# ============================================================

@dataclass
class ExpressionHistoryEntry:

    expression: str
    valid: bool = True
    message: str = ""

    
# # ============================================================
# # FILTER EDITOR DIALOG
# # ============================================================

from dataclasses import dataclass
import re

from PyQt6 import QtCore, QtWidgets


@dataclass
class FilterDefinition:
    id: str
    name: str
    filter_type: str
    value: object
    enabled: bool = True
    description: str = ""


class FilterEditorDialog(QtWidgets.QDialog):
    """
    Generic TreeNode field filter editor.

    Does not access:
        - SQL
        - Database
        - FileMap
        - TreeManager
        - Lazy loader

    Creates a filter definition for the filter manager.

    Supports arbitrary nested fields through TreeFieldResolver.
    """

    OPERATORS = {
        "Contains": "contains",
        "Does not contain": "not_contains",
        "Equals": "equals",
        "Does not equal": "not_equals",
        "Starts with": "startswith",
        "Ends with": "endswith",
        "Wildcard match": "glob",
        "Regular expression": "regex",
        "Greater than": "gt",
        "Greater than or equal": "gte",
        "Less than": "lt",
        "Less than or equal": "lte",
        "Is empty": "is_empty",
        "Is not empty": "is_not_empty",
    }

    def __init__(
        self,
        definition=None,
        filter_types=None,
        parent=None,
    ):
        super().__init__(parent)

        self.definition = definition

        self.filter_types = filter_types or []

        self.setWindowTitle(
            "Edit Filter" if definition else "Add Filter"
        )

        self.setMinimumWidth(460)

        self._build_ui()
        self._connect_signals()

        if definition:
            self._load_definition(definition)

        self._update_help()

    # --------------------------------------------------
    # UI
    # --------------------------------------------------

    def _build_ui(self):

        layout = QtWidgets.QVBoxLayout(self)

        form = QtWidgets.QFormLayout()
        form.setSpacing(9)

        self.id_edit = QtWidgets.QLineEdit()
        self.id_edit.setPlaceholderText("e.g. filename_txt")

        self.name_edit = QtWidgets.QLineEdit()
        self.name_edit.setPlaceholderText(
            "e.g. Text files"
        )

        # Arbitrary TreeNode field.
        self.field_edit = QtWidgets.QComboBox()
        self.field_edit.setEditable(True)

        self.field_edit.addItems(NODE_FIELD_NAMES)

        self.field_edit.setCurrentText("name")

        self.operator_combo = QtWidgets.QComboBox()

        for label, operator in self.OPERATORS.items():
            self.operator_combo.addItem(label, operator)

        self.value_edit = QtWidgets.QLineEdit()
        self.value_edit.setPlaceholderText(
            "e.g. *Tree* or *.txt"
        )

        self.description_edit = QtWidgets.QLineEdit()
        self.description_edit.setPlaceholderText(
            "Optional description"
        )

        self.enabled_check = QtWidgets.QCheckBox(
            "Filter enabled"
        )
        self.enabled_check.setChecked(True)

        form.addRow("Filter ID:", self.id_edit)
        form.addRow("Display name:", self.name_edit)
        form.addRow("Node field:", self.field_edit)
        form.addRow("Operator:", self.operator_combo)
        form.addRow("Value:", self.value_edit)
        form.addRow("Description:", self.description_edit)
        form.addRow("", self.enabled_check)

        layout.addLayout(form)

        self.help_label = QtWidgets.QLabel()
        self.help_label.setWordWrap(True)

        self.help_label.setStyleSheet(
            "color: #ffaa00; padding: 5px;"
        ) # palette(mid)

        layout.addWidget(self.help_label)

        self.error_label = QtWidgets.QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet(
            "color: #d05050; padding: 3px;"
        )

        layout.addWidget(self.error_label)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            |
            QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )

        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)

        layout.addWidget(buttons)

    # --------------------------------------------------
    # SIGNALS
    # --------------------------------------------------

    def _connect_signals(self):

        self.operator_combo.currentIndexChanged.connect(
            self._update_help
        )

        self.operator_combo.currentIndexChanged.connect(
            self._update_value_enabled
        )

    # --------------------------------------------------
    # LOAD
    # --------------------------------------------------

    def _load_definition(self, definition):

        self.id_edit.setText(definition.id)
        self.name_edit.setText(definition.name)

        self.description_edit.setText(
            definition.description
        )

        self.enabled_check.setChecked(
            definition.enabled
        )

        # Field
        self.field_edit.setCurrentText(
            definition.field or "name"
        )

        # Operator
        index = self.operator_combo.findData(
            definition.operator
        )

        if index >= 0:
            self.operator_combo.setCurrentIndex(index)

        # Value
        value = definition.value

        self.value_edit.setText(
            "" if value is None else str(value)
        )

        self._update_help()
        self._update_value_enabled()

    # --------------------------------------------------
    # HELP
    # --------------------------------------------------

    def _update_help(self):

        operator = self.operator_combo.currentData()

        descriptions = {
            "contains": "Matches when the field contains the text.",
            "not_contains": "Matches when the field does not contain the text.",
            "equals": "Matches an exact value.",
            "not_equals": "Matches when values differ.",
            "startswith": "Matches values starting with the text.",
            "endswith": "Matches values ending with the text.",
            "glob": "Supports wildcards: *, ?, and character ranges.",
            "regex": "Matches using a regular expression.",
            "gt": "Matches numeric or date values greater than the target.",
            "gte": "Matches values greater than or equal to the target.",
            "lt": "Matches values less than the target.",
            "lte": "Matches values less than or equal to the target.",
            "is_empty": "Matches missing, None or empty values.",
            "is_not_empty": "Matches populated values.",
        }

        self.help_label.setText(
            descriptions.get(operator, "")
        )

    def _update_value_enabled(self):

        operator = self.operator_combo.currentData()

        self.value_edit.setEnabled(
            operator not in ("is_empty", "is_not_empty")
        )

    # --------------------------------------------------
    # VALIDATION
    # --------------------------------------------------

    def _validate(self):

        filter_id = self.id_edit.text().strip()
        name = self.name_edit.text().strip()
        field = self.field_edit.currentText().strip()

        operator = self.operator_combo.currentData()
        value = self.value_edit.text().strip()

        if not filter_id:
            return False, "Filter ID cannot be empty."

        if not re.fullmatch(
            r"[A-Za-z_][A-Za-z0-9_]*",
            filter_id
        ):
            return False, "Invalid filter ID."

        if not name:
            return False, "Filter name cannot be empty."

        if not field:
            return False, "Node field cannot be empty."

        if not operator:
            return False, "Select an operator."

        if operator not in ("is_empty", "is_not_empty"):
            if not value:
                return False, "Filter value cannot be empty."

        if operator == "regex" and value:

            try:
                re.compile(value, re.IGNORECASE)
            except re.error as exc:
                return False, f"Invalid regular expression: {exc}"

        if operator in ("gt", "gte", "lt", "lte"):

            try:
                float(value)
            except ValueError:
                return False, "Numeric comparisons require a number."

        return True, ""

    # --------------------------------------------------
    # ACCEPT
    # --------------------------------------------------

    def _accept(self):

        valid, message = self._validate()

        if not valid:
            self.error_label.setText(message)
            return

        self.error_label.clear()
        self.accept()

    # --------------------------------------------------
    # RESULT
    # --------------------------------------------------

        # --------------------------------------------------
    # RESULT
    # --------------------------------------------------

    def get_definition(self) -> FilterData:
        """
        Return a complete FilterData instance.

        The dialog does not assign runtime predicates.
        Those belong to the filter engine.
        """

        return FilterData(
            id=self.id_edit.text().strip(),
            name=self.name_edit.text().strip(),
            filter_type="field",
            field=self.field_edit.currentText().strip(),
            operator=self.operator_combo.currentData(),
            value=self.value_edit.text().strip(),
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

class FilterValueDialog(QtWidgets.QDialog):

    def __init__(
        self,
        operation,
        operator,
        value=None,
        parent=None
    ):
        super().__init__(parent)

        self.operation = operation
        self.operator = operator
        self.value = value

        self.setWindowTitle(f"Configure {operation}")
        self.setMinimumWidth(360)

        self._build_ui()
        self._load_value()

    def _build_ui(self):

        layout = QtWidgets.QFormLayout(self)

        # ---------------------------------------------
        # ID
        # ---------------------------------------------

        if self.operation == "id":

            self.value_widget = QtWidgets.QSpinBox()
            self.value_widget.setRange(0, 2147483647)

            layout.addRow("ID:", self.value_widget)

        # ---------------------------------------------
        # SIZE
        # ---------------------------------------------

        elif self.operation == "size":

            self.value_widget = QtWidgets.QDoubleSpinBox()
            self.value_widget.setRange(0, 1e15)
            self.value_widget.setDecimals(2)

            self.unit_combo = QtWidgets.QComboBox()
            self.unit_combo.addItems([
                "bytes",
                "kb",
                "mb",
                "gb",
                "tb",
            ])

            row = QtWidgets.QHBoxLayout()
            row.addWidget(self.value_widget)
            row.addWidget(self.unit_combo)

            layout.addRow("File size:", row)

        # ---------------------------------------------
        # DATES
        # ---------------------------------------------

        elif self.operation.startswith("dt_"):

            self.value_widget = QtWidgets.QDateTimeEdit()
            self.value_widget.setCalendarPopup(True)

            self.value_widget.setDisplayFormat(
                "yyyy-MM-dd HH:mm:ss"
            )

            self.value_widget.setDateTime(
                QtCore.QDateTime.currentDateTime()
            )

            layout.addRow("Date/time:", self.value_widget)

        # ---------------------------------------------
        # TEXT
        # ---------------------------------------------

        else:

            self.value_widget = QtWidgets.QLineEdit()

            self.value_widget.setPlaceholderText(
                "Enter filter value..."
            )

            layout.addRow("Value:", self.value_widget)

        # ---------------------------------------------
        # BUTTONS
        # ---------------------------------------------

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok |
            QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )

        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout.addRow(buttons)

    # ---------------------------------------------
    # LOAD EXISTING VALUE
    # ---------------------------------------------

    def _load_value(self):

        if self.value is None:
            return

        # SIZE
        if self.operation == "size":

            if isinstance(self.value, str):

                number, unit = (
                    SQLG.separate_file_size_value_and_unit(
                        self.value
                    )
                )

                if number is not None:
                    self.value_widget.setValue(number)

                if unit:
                    index = self.unit_combo.findText(
                        unit.lower()
                    )

                    if index >= 0:
                        self.unit_combo.setCurrentIndex(index)

            elif isinstance(self.value, (int, float)):

                self.value_widget.setValue(float(self.value))

        # DATE
        elif self.operation.startswith("dt_"):

            if isinstance(self.value, str):

                parsed = QtCore.QDateTime.fromString(
                    self.value,
                    QtCore.Qt.DateFormat.ISODate
                )

                if parsed.isValid():
                    self.value_widget.setDateTime(parsed)

            elif isinstance(self.value, (datetime,)):

                self.value_widget.setDateTime(
                    QtCore.QDateTime(
                        self.value
                    )
                )

        # ID
        elif self.operation == "id":

            try:
                self.value_widget.setValue(int(self.value))
            except (TypeError, ValueError):
                pass

        # TEXT
        else:

            self.value_widget.setText(str(self.value))

    # ---------------------------------------------
    # RETURN VALUE
    # ---------------------------------------------

    def get_value(self):

        if self.operation == "size":

            number = self.value_widget.value()
            unit = self.unit_combo.currentText()

            return f"{number:g}{unit}"

        if self.operation.startswith("dt_"):

            return self.value_widget.dateTime().toString(
                QtCore.Qt.DateFormat.ISODate
            )

        if self.operation == "id":

            return str(self.value_widget.value())

        return self.value_widget.text().strip()
    
class TreeNodeFieldResolver:

    def get_value(self, node, field):

        if node is None:
            return None

        parts = field.split(".")

        value = node

        for part in parts:

            if value is None:
                return None

            if isinstance(value, dict):

                value = value.get(part)

            elif hasattr(value, part):

                value = getattr(value, part)

            else:
                return None

        return value

    def has_field(self, node, field):

        sentinel = object()

        return self._get_value(
            node,
            field,
            sentinel
        ) is not sentinel

    def _get_value(self, node, field, default):

        parts = field.split(".")
        value = node

        for part in parts:

            if isinstance(value, dict):

                if part not in value:
                    return default

                value = value[part]

            elif hasattr(value, part):

                value = getattr(value, part)

            else:
                return default

        return value

class TreeNodePredicateEngine:

    def __init__(self):

        self.resolver = TreeNodeFieldResolver()

        self.operators = {
            "equals": operator.eq,
            "not_equals": operator.ne,
            "greater_than": operator.gt,
            "greater_equal": operator.ge,
            "less_than": operator.lt,
            "less_equal": operator.le,
            "contains": self._contains,
            "starts_with": self._starts_with,
            "ends_with": self._ends_with,
            "wildcard": self._wildcard,
            "regex": self._regex,
        }

    def _contains(self, actual, expected):

        if actual is None:
            return False

        return str(expected).casefold() in str(
            actual
        ).casefold()

    def _starts_with(self, actual, expected):

        return (
            actual is not None
            and str(actual).casefold().startswith(
                str(expected).casefold()
            )
        )

    def _ends_with(self, actual, expected):

        return (
            actual is not None
            and str(actual).casefold().endswith(
                str(expected).casefold()
            )
        )

    def _wildcard(self, actual, expected):

        if actual is None:
            return False

        return fnmatch.fnmatchcase(
            str(actual).casefold(),
            str(expected).casefold()
        )

    def _regex(self, actual, expected):

        if actual is None:
            return False

        return bool(
            re.search(
                str(expected),
                str(actual),
                re.IGNORECASE
            )
        )

    def matches(self, node, field, op, expected):

        actual = self.resolver.get_value(
            node,
            field
        )

        predicate = self.operators.get(op)

        if predicate is None:
            raise ValueError(
                f"Unknown operator: {op}"
            )

        try:
            return bool(predicate(actual, expected))

        except (TypeError, ValueError):
            return False


class TreeNodeFieldResolver:
    """
    Resolves arbitrary fields from TreeNode objects.

    Supports:
        - Object attributes
        - Dictionaries
        - Nested dictionaries
        - Lists and tuples
        - Numeric list indices
    """

    MISSING = object()

    def get_value(self, node, field, default=None):

        value = self.resolve(node, field)

        if value is self.MISSING:
            return default

        return value

    def resolve(self, node, field):

        if node is None:
            return self.MISSING

        if not isinstance(field, str) or not field:
            return self.MISSING

        parts = field.split(".")

        value = node

        for part in parts:

            if value is None:
                return self.MISSING

            if isinstance(value, dict):

                if part not in value:
                    return self.MISSING

                value = value[part]

            elif isinstance(value, (list, tuple)):

                try:
                    value = value[int(part)]
                except (ValueError, IndexError):
                    return self.MISSING

            else:

                try:
                    value = getattr(value, part)
                except AttributeError:
                    return self.MISSING

        return value

    def has_field(self, node, field):

        return (
            self.resolve(node, field)
            is not self.MISSING
        )

    def discover_fields(
        self,
        node,
        prefix="",
        max_depth=5,
    ):
        """
        Discover fields recursively.

        Does not load data or modify objects.
        """

        fields = set()

        if node is None or max_depth < 0:
            return fields

        if isinstance(node, dict):

            for key, value in node.items():

                field = (
                    f"{prefix}.{key}"
                    if prefix
                    else str(key)
                )

                fields.add(field)

                if isinstance(value, (dict, list, tuple)):
                    fields.update(
                        self.discover_fields(
                            value,
                            field,
                            max_depth - 1,
                        )
                    )

        elif isinstance(node, (list, tuple)):

            for index, value in enumerate(node):

                field = f"{prefix}.{index}"

                fields.add(field)

                if isinstance(value, (dict, list, tuple)):
                    fields.update(
                        self.discover_fields(
                            value,
                            field,
                            max_depth - 1,
                        )
                    )

        elif hasattr(node, "__dict__"):

            for key, value in vars(node).items():

                if key.startswith("_"):
                    continue

                field = (
                    f"{prefix}.{key}"
                    if prefix
                    else key
                )

                fields.add(field)

                if isinstance(value, (dict, list, tuple)):
                    fields.update(
                        self.discover_fields(
                            value,
                            field,
                            max_depth - 1,
                        )
                    )

        return fields
    
    def discover_tree_fields(
        self,
        root,
        max_depth=5,
    ):

        fields = set()

        visited = set()
        def walk(node):
            if node is None or id(node) in visited:
                return

            visited.add(id(node))
            fields.update(
                self.discover_fields(node)
            )

            for child in node.children:
                walk(child)

        walk(root)

        return sorted(fields)
