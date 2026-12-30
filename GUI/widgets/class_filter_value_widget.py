# class_filter_value_widget.py

import re
from datetime import datetime

from PyQt6 import QtCore, QtWidgets, QtGui

from class_file_manipulate import FileManipulate
from class_sql_search_query import SQLSearchGenerator


FM = FileManipulate()
SQLG = SQLSearchGenerator()

# Existing conversions
to_bytes = SQLG.to_bytes

# Existing datetime validation
check_dt_type = SQLG.check_dt_type

# Existing size parsing
separate_file_size_value_and_unit = (
    SQLG.separate_file_size_value_and_unit
)

class FilterValueWidget(QtWidgets.QWidget):
    """
    Field-aware filter value editor.

    Responsibilities:
        - Select editor according to field type.
        - Select editor according to datetime format.
        - Validate values.
        - Normalize sizes into bytes.
        - Validate regular expressions.
        - Preserve partial date/time expressions.
        - Return normalized filter values.

    Does not:
        - Execute SQL.
        - Evaluate tree nodes.
        - Modify FilterData.
        - Perform filtering.
    """
    valueChanged = QtCore.pyqtSignal()

    def __init__(self, field_types,node_types,no_value_operators, parent=None):
        super().__init__(parent)

        self.FIELD_TYPES=field_types
        self.NODE_TYPES=node_types
        self.NO_VALUE_OPERATORS=no_value_operators
        no_value_operators
        self.field = "name"
        self.operator = "contains"
        self.editor = None
        self._loading_value = False

        self._build_ui()

    def _build_ui(self):
        """
        Construct the widget.
        """

        self.layout = QtWidgets.QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)

        self.editor_container = QtWidgets.QWidget()
        self.editor_layout = QtWidgets.QVBoxLayout(
            self.editor_container
        )

        self.editor_layout.setContentsMargins(0, 0, 0, 0)

        self.layout.addWidget(self.editor_container)

        self.error_label = QtWidgets.QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet(
            "color: #d05050;"
        )

        self.layout.addWidget(self.error_label)

        self.set_field("name")

    def set_field(self, field):
        """
        Configure the editor for a particular TreeNode field.
        """

        if field not in self.FIELD_TYPES:
            raise ValueError(f"Unsupported field: {field}")

        self.field = field
        self._rebuild_editor()

    def set_operator(self, operator):
        """
        Configure the selected operator.
        """

        self.operator = operator

        no_value = operator in (
            "is_empty",
            "is_not_empty",
        )

        self.editor_container.setEnabled(not no_value)

    def set_field(self, field):

        if field not in self.FIELD_TYPES:
            raise ValueError(f"Unsupported field: {field}")

        self.field = field
        self._rebuild_editor()

        self._update_operator_enabled()


    def set_operator(self, operator):

        self.operator = operator

        self._update_operator_enabled()


    def _update_operator_enabled(self):

        no_value = self.operator in self.NO_VALUE_OPERATORS

        self.editor_container.setEnabled(not no_value)

    
    def _rebuild_editor(self):
        """
        Replace the current editor according to field type.

        Supported:
            text
            path
            filename
            alphanumeric
            node_type
            size
            datetime
            integer
            optional_integer
            optional_text
            mount
        """

        # --------------------------------------------------
        # REMOVE EXISTING EDITORS
        # --------------------------------------------------

        while self.editor_layout.count():

            item = self.editor_layout.takeAt(0)
            widget = item.widget()

            if widget:
                widget.deleteLater()

        field_type = self.FIELD_TYPES[self.field]
        self.editor = None

        # --------------------------------------------------
        # NODE TYPE
        # --------------------------------------------------

        if field_type == "node_type":
            self.editor = QtWidgets.QComboBox()
            self.editor.addItems(self.NODE_TYPES)

        # --------------------------------------------------
        # SIZE
        # --------------------------------------------------

        elif field_type == "size":
            self.editor = QtWidgets.QLineEdit()
            self.editor.setPlaceholderText(
                "e.g. 1024, 12Kb, 2.5MB, 1GB, ER"
            )

        # --------------------------------------------------
        # DATETIME
        # --------------------------------------------------
        elif field_type == "datetime":
            self._build_datetime_editor()
            return

        # --------------------------------------------------
        # INTEGER
        # --------------------------------------------------

        elif field_type == "integer":
            self.editor = QtWidgets.QLineEdit()
            self.editor.setPlaceholderText(
                "Enter integer..."
            )

            # Regex validation instead of QIntValidator:
            # avoids artificial 32-bit limits on database IDs.
            self.editor.setValidator(
                QtGui.QRegularExpressionValidator(
                    QtCore.QRegularExpression(
                        r"[+-]?\d*"
                    ),
                    self.editor
                )
            )

        # --------------------------------------------------
        # OPTIONAL INTEGER
        # --------------------------------------------------

        elif field_type == "optional_integer":
            self.editor = QtWidgets.QLineEdit()
            self.editor.setPlaceholderText(
                "Enter integer or leave empty..."
            )
            self.editor.setValidator(
                QtGui.QRegularExpressionValidator(
                    QtCore.QRegularExpression(
                        r"[+-]?\d*"
                    ),
                    self.editor
                )
            )

        # --------------------------------------------------
        # TEXT
        # --------------------------------------------------

        elif field_type == "text":
            self.editor = QtWidgets.QLineEdit()
            self.editor.setPlaceholderText(
                "Enter text..."
            )

        # --------------------------------------------------
        # OPTIONAL TEXT
        # --------------------------------------------------
        elif field_type == "optional_text":
            self.editor = QtWidgets.QLineEdit()
            self.editor.setPlaceholderText(
                "Enter text or leave empty..."
            )

        # --------------------------------------------------
        # PATH
        # --------------------------------------------------
        elif field_type == "path":
            self.editor = QtWidgets.QLineEdit()
            self.editor.setPlaceholderText(
                "Enter path or wildcard..."
            )

        # --------------------------------------------------
        # FILENAME
        # --------------------------------------------------
        elif field_type == "filename":
            self.editor = QtWidgets.QLineEdit()
            self.editor.setPlaceholderText(
                "Enter filename..."
            )

        # --------------------------------------------------
        # ALPHANUMERIC
        # --------------------------------------------------
        elif field_type == "alphanumeric":
            self.editor = QtWidgets.QLineEdit()
            self.editor.setPlaceholderText(
                "Letters and numbers only..."
            )
            self.editor.setValidator(
                QtGui.QRegularExpressionValidator(
                    QtCore.QRegularExpression(
                        r"[A-Za-z0-9]*"
                    ),
                    self.editor
                )
            )

        # --------------------------------------------------
        # MOUNT
        # --------------------------------------------------
        elif field_type == "mount":
            self.editor = QtWidgets.QLineEdit()
            self.editor.setPlaceholderText(
                "e.g. /home/, /, C:\\ or leave empty..."
            )

        # --------------------------------------------------
        # UNKNOWN FIELD TYPE
        # --------------------------------------------------
        else:
            raise ValueError(
                f"Unsupported field type: {field_type}"
            )
        # --------------------------------------------------
        # ADD EDITOR
        # --------------------------------------------------
        self.editor_layout.addWidget(self.editor)

        # --------------------------------------------------
        # SIGNALS
        # --------------------------------------------------
        if isinstance(self.editor, QtWidgets.QLineEdit):
            self.editor.textChanged.connect(
                self._on_value_changed
            )

        elif isinstance(self.editor, QtWidgets.QComboBox):
            self.editor.currentIndexChanged.connect(
                self._on_value_changed
            )

    def _parse_size(self, raw):
        """
        Parse a human-readable size into bytes.

        ER represents an unidentified / inaccessible file.
        """

        raw = raw.strip().lower().replace(" ", "")

        if not raw:
            return None

        # Special error / unidentified size
        if raw == "er":
            return -1

        pattern = (
            r"(\d+(?:\.\d+)?)"
            r"(bytes|by|kb|mb|gb|tb)?"
        )

        match = re.fullmatch(pattern, raw)

        if not match:
            raise ValueError(
                "Invalid size. Examples: 1024, 12Kb, 2.5MB, ER."
            )

        number = float(match.group(1))
        unit = match.group(2) or "bytes"

        if number < 0:
            raise ValueError("Size cannot be negative.")

        result = SQLG.to_bytes(unit, number)

        if result is None:
            raise ValueError("Unable to convert size.")

        return result
    

    def _build_datetime_editor(self):
        """
        Build datetime editor.

        Supports:
            - Full datetime
            - Date only
            - Time only
            - Custom SQL-compatible date/time expressions

        Values are returned as timezone-naive ISO strings.
        """

        # --------------------------------------------------
        # CONTAINER
        # --------------------------------------------------

        self.datetime_container = QtWidgets.QWidget()

        container_layout = QtWidgets.QVBoxLayout(
            self.datetime_container
        )

        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(5)

        # --------------------------------------------------
        # MODE SELECTOR
        # --------------------------------------------------

        self.datetime_mode = QtWidgets.QComboBox()

        self.datetime_mode.addItem(
            "Date and time",
            "datetime"
        )

        self.datetime_mode.addItem(
            "Date only",
            "date"
        )

        self.datetime_mode.addItem(
            "Time only",
            "time"
        )

        self.datetime_mode.addItem(
            "Custom expression",
            "custom"
        )

        container_layout.addWidget(
            self.datetime_mode
        )

        # --------------------------------------------------
        # EDITOR STACK
        # --------------------------------------------------

        self.datetime_stack = QtWidgets.QStackedWidget()

        container_layout.addWidget(
            self.datetime_stack
        )

        # ==================================================
        # 1. DATETIME
        # ==================================================

        self.datetime_edit = QtWidgets.QDateTimeEdit()
        self.datetime_edit.setCalendarPopup(True)
        self.datetime_edit.setDisplayFormat(
            "yyyy-MM-dd HH:mm:ss"
        )

        self.datetime_edit.setDateTime(
            QtCore.QDateTime.currentDateTime()
        )

        self.datetime_edit.setSpecialValueText("")
        self.datetime_stack.addWidget(
            self.datetime_edit
        )

        # ==================================================
        # 2. DATE
        # ==================================================

        self.date_edit = QtWidgets.QDateEdit()

        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat(
            "yyyy-MM-dd"
        )

        self.date_edit.setDate(
            QtCore.QDate.currentDate()
        )

        self.datetime_stack.addWidget(
            self.date_edit
        )

        # ==================================================
        # 3. TIME
        # ==================================================

        self.time_edit = QtWidgets.QTimeEdit()
        self.time_edit.setDisplayFormat(
            "HH:mm:ss"
        )
        self.time_edit.setTime(
            QtCore.QTime.currentTime()
        )

        self.datetime_stack.addWidget(
            self.time_edit
        )

        # ==================================================
        # 4. CUSTOM EXPRESSION
        # ==================================================
        self.datetime_custom_edit = QtWidgets.QLineEdit()
        self.datetime_custom_edit.setPlaceholderText(
            "e.g. 2026-12, 2026, 17:00:00"
        )

        self.datetime_custom_edit.setClearButtonEnabled(
            True
        )

        self.datetime_stack.addWidget(
            self.datetime_custom_edit
        )

        # --------------------------------------------------
        # MODE CHANGED
        # --------------------------------------------------
        def change_mode(index):
            self.datetime_stack.setCurrentIndex(index)
            self._on_value_changed()

        self.datetime_mode.currentIndexChanged.connect(
            change_mode
        )

        # --------------------------------------------------
        # VALUE CHANGED
        # --------------------------------------------------
        self.datetime_edit.dateTimeChanged.connect(
            self._on_value_changed
        )
        self.date_edit.dateChanged.connect(
            self._on_value_changed
        )
        self.time_edit.timeChanged.connect(
            self._on_value_changed
        )
        self.datetime_custom_edit.textChanged.connect(
            self._on_value_changed
        )
        # --------------------------------------------------
        # ADD TO MAIN EDITOR
        # --------------------------------------------------
        self.editor_layout.addWidget(
            self.datetime_container
        )

        # Maintain compatibility with the generic editor API.
        self.editor = self.datetime_edit

    def _on_value_changed(self, *args):
        """
        Handle editor changes.

        Clears previous validation errors and optionally
        notifies the parent widget that the value changed.
        """
        if self._loading_value:
            return
    
        # Clear previous validation error.
        if hasattr(self, "error_label"):
            self.error_label.clear()

        # Notify listeners, if the signal exists.
        if hasattr(self, "valueChanged"):
            self.valueChanged.emit()
    
    def setPlaceholderText(self, text):
        if isinstance(self.editor, QtWidgets.QLineEdit):
            self.editor.setPlaceholderText(text)
    
    def set_value(self, value):
        """
        Load an existing filter value into the appropriate editor.

        Values are displayed in their editable representation.
        """
        self._loading_value = True

        try:
            self._set_value(value)

        finally:
            self._loading_value = False


    def _set_value(self, value):
        
        if value is None:
            return
        field_type = self.FIELD_TYPES[self.field]

        # --------------------------------------------------
        # NODE TYPE
        # --------------------------------------------------
        if field_type == "node_type":
            index = self.editor.findText(str(value))
            if index >= 0:
                self.editor.setCurrentIndex(index)

        # --------------------------------------------------
        # SIZE
        # --------------------------------------------------
        elif field_type == "size":
            # Internal values are bytes.
            # Display ER for the -1 sentinel.
            if isinstance(value, (int, float)):
                if value == -1:
                    self.editor.setText("ER")
                else:
                    self.editor.setText(str(value))
            else:
                self.editor.setText(str(value))

        # --------------------------------------------------
        # DATETIME
        # --------------------------------------------------
        elif field_type == "datetime":
            raw = str(value).strip()
            # Time only
            _, is_time = SQLG.is_time_hhmmss_format(raw)
            if is_time:
                self.datetime_mode.setCurrentIndex(2)
                parsed = QtCore.QTime.fromString(
                    raw,
                    "HH:mm:ss"
                )
                if parsed.isValid():
                    self.time_edit.setTime(parsed)
                else:
                    self.datetime_mode.setCurrentIndex(3)
                    self.datetime_custom_edit.setText(raw)

            # Date / partial date
            elif SQLG.check_dt_type(raw):
                parsed_date = QtCore.QDate.fromString(
                    raw,
                    "yyyy-MM-dd"
                )
                if parsed_date.isValid():
                    self.datetime_mode.setCurrentIndex(1)
                    self.date_edit.setDate(parsed_date)
                else:
                    parsed_datetime = QtCore.QDateTime.fromString(
                        raw,
                        "yyyy-MM-dd'T'HH:mm:ss"
                    )
                    if parsed_datetime.isValid():
                        self.datetime_mode.setCurrentIndex(0)
                        self.datetime_edit.setDateTime(
                            parsed_datetime
                        )
                    else:
                        self.datetime_mode.setCurrentIndex(3)
                        self.datetime_custom_edit.setText(raw)
            else:
                self.datetime_mode.setCurrentIndex(3)
                self.datetime_custom_edit.setText(raw)

        # --------------------------------------------------
        # INTEGER
        # --------------------------------------------------
        elif field_type in (
            "integer",
            "optional_integer",
        ):
            self.editor.setText(str(value))

        # --------------------------------------------------
        # TEXT
        # --------------------------------------------------
        else:
            self.editor.setText(str(value))

    def value(self):
        """
        Return the normalized filter value.

        Returns:
            int: Size in bytes.
            int: Integer fields.
            str: Text and datetime fields.
            None: Empty optional fields or empty operators.
        """
        if self.operator in self.NO_VALUE_OPERATORS:
            return None

        field_type = self.FIELD_TYPES[self.field]

        # --------------------------------------------------
        # NODE TYPE
        # --------------------------------------------------
        if field_type == "node_type":
            return self.editor.currentText()

        # --------------------------------------------------
        # SIZE
        # --------------------------------------------------
        if field_type == "size":
            raw = self.editor.text().strip()
            if not raw:
                return None
            return self._parse_size(raw)

        # --------------------------------------------------
        # DATETIME
        # --------------------------------------------------
        if field_type == "datetime":
            mode = self.datetime_mode.currentData()
            if mode == "datetime":
                return self.datetime_edit.dateTime().toString(
                    "yyyy-MM-dd'T'HH:mm:ss"
                )

            if mode == "date":
                return self.date_edit.date().toString(
                    "yyyy-MM-dd"
                )
            if mode == "time":
                return self.time_edit.time().toString(
                    "HH:mm:ss"
                )
            return self.datetime_custom_edit.text().strip()

        # --------------------------------------------------
        # INTEGER
        # --------------------------------------------------
        if field_type in (
            "integer",
            "optional_integer",
        ):
            raw = self.editor.text().strip()
            if not raw:
                return None
            return int(raw)

        # --------------------------------------------------
        # TEXT
        # --------------------------------------------------
        return self.editor.text().strip()
    
    def validate(self):
        """
        Validate the current editor value.

        Returns:
            tuple: (valid, error_message)
        """
        if self.operator in self.NO_VALUE_OPERATORS:
            return True, ""
        field_type = self.FIELD_TYPES[self.field]

        # --------------------------------------------------
        # NODE TYPE
        # --------------------------------------------------
        if field_type == "node_type":
            if not self.editor.currentText():
                return False, "Select a node type."
            return True, ""

        # --------------------------------------------------
        # RAW VALUE
        # --------------------------------------------------
        if field_type == "datetime":
            raw = self.value() #self.datetime_custom_edit.text().strip()
            mode = self.datetime_mode.currentData()
        else:
            raw = self.editor.text().strip()
            mode = None

        # --------------------------------------------------
        # EMPTY VALUES
        # --------------------------------------------------
        if not raw:
            if field_type in (
                "optional_integer",
                "optional_text",
                "mount",
            ):
                return True, ""
            return False, "A value is required."

        # --------------------------------------------------
        # SIZE
        # --------------------------------------------------
        if field_type == "size":
            try:
                self._parse_size(raw)

            except (ValueError, TypeError, OverflowError) as exc:
                return False, str(exc)
            return True, ""

        # --------------------------------------------------
        # DATETIME
        # --------------------------------------------------
        if field_type == "datetime":
            if mode == "datetime":
                if not self.datetime_edit.dateTime().isValid():
                    return False, "Invalid datetime."
                return True, ""

            if mode == "date":
                if not self.date_edit.date().isValid():
                    return False, "Invalid date."
                return True, ""

            if mode == "time":
                if not self.time_edit.time().isValid():
                    return False, "Invalid time."
                return True, ""

            if not SQLG.check_dt_type(raw):
                return False, "Invalid date/time expression."
            return True, ""

        # --------------------------------------------------
        # INTEGER
        # --------------------------------------------------
        if field_type in (
            "integer",
            "optional_integer",
        ):
            if not re.fullmatch(r"[+-]?\d+", raw):
                return False, "Please enter a valid integer."
            return True, ""

        # --------------------------------------------------
        # ALPHANUMERIC
        # --------------------------------------------------
        if field_type == "alphanumeric":
            if not re.fullmatch(r"[A-Za-z0-9]+", raw):
                return False, "Only letters and numbers are allowed."

        # --------------------------------------------------
        # FILENAME
        # --------------------------------------------------
        if field_type == "filename":
            if not FM.valid_characters_in_filename(raw):
                return False, "Filename contains invalid characters."

        # --------------------------------------------------
        # PATH / MOUNT
        # --------------------------------------------------
        if field_type in ("path", "mount") or "path" in field_type:
            if not FM.valid_characters_in_path(raw): #any(ord(char) < 32 for char in raw):
                return False, "Invalid control characters."

        # --------------------------------------------------
        # REGEX
        # --------------------------------------------------
        if self.operator == "regex":

            try:
                re.compile(raw, re.IGNORECASE)
            except re.error as exc:
                return False, f"Invalid regular expression: {exc}"
        return True, ""