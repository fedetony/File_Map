# class_filter_expression_editor.py

import re

from PyQt6 import QtCore, QtGui, QtWidgets

from controllers.class_node_filter_manager import (
    FilterNode,
    AndNode,
    OrNode,
)

from widgets.class_optionpopup_widget import OptionPopup
from functional.class_icons import *

LOGICAL_OPERATORS = [
    "&&",
    "||",
    "(",
    ")",
]

# ============================================================
# EXPRESSION PARSER
# ============================================================

class FilterExpressionParser:
    """
    Parses filter expressions.

    Supported syntax:

        f1

        f1 && f2

        f1 || f2

        f1 && (f2 || f3)

        (f1 || f2) && (f3 || f4)

    AND has higher precedence than OR.

    NOT is intentionally not supported.
    """

    def __init__(self, text):

        self.text = str(text or "")
        self.pos = 0
        self.length = len(self.text)

    def parse(self):

        self._skip_spaces()

        if self.pos >= self.length:
            raise ValueError("Expression is empty.")

        result = self._parse_or()

        self._skip_spaces()

        if self.pos < self.length:
            raise ValueError(
                f"Unexpected text at position {self.pos}: "
                f"{self.text[self.pos:]!r}"
            )

        return result

    def _parse_or(self):

        children = [self._parse_and()]

        while True:

            self._skip_spaces()

            if self._match("||"):
                children.append(self._parse_and())
            else:
                break

        if len(children) == 1:
            return children[0]

        return OrNode(children)

    def _parse_and(self):

        children = [self._parse_primary()]

        while True:

            self._skip_spaces()

            if self._match("&&"):
                children.append(self._parse_primary())
            else:
                break

        if len(children) == 1:
            return children[0]

        return AndNode(children)

    def _parse_primary(self):

        self._skip_spaces()

        if self._match("("):

            expression = self._parse_or()

            self._skip_spaces()

            if not self._match(")"):
                raise ValueError(
                    f"Missing ')' at position {self.pos}."
                )

            return expression

        return self._parse_filter()

    def _parse_filter(self):

        self._skip_spaces()

        match = re.match(
            r"[A-Za-z_][A-Za-z0-9_]*",
            self.text[self.pos:]
        )

        if not match:
            raise ValueError(
                f"Expected filter ID at position {self.pos}."
            )

        filter_id = match.group(0)

        self.pos += len(filter_id)

        return FilterNode(filter_id)

    def _skip_spaces(self):

        while (
            self.pos < self.length
            and self.text[self.pos].isspace()
        ):
            self.pos += 1

    def _match(self, value):

        if self.text.startswith(value, self.pos):

            self.pos += len(value)

            return True

        return False


def parse_filter_expression(text):
    """
    Parse a textual filter expression.

    Returns:
        FilterNode / AndNode / OrNode
    """

    return FilterExpressionParser(text).parse()

# ============================================================
# EXPRESSION VALIDATION
# ============================================================

def validate_filter_expression(expression, filter_manager):
    """
    Validate that every referenced filter ID exists.

    Disabled filters are permitted for now.
    Their evaluation follows NodeFilter.matches().
    """

    if isinstance(expression, FilterNode):

        if not filter_manager.has_filter(expression.filter_id):

            raise ValueError(
                f"Unknown filter ID: {expression.filter_id!r}"
            )

        return True

    if isinstance(expression, (AndNode, OrNode)):

        if not expression.children:
            raise ValueError(
                "Logical expression contains no children."
            )

        for child in expression.children:
            validate_filter_expression(
                child,
                filter_manager
            )

        return True

    raise TypeError(
        f"Unknown expression type: "
        f"{type(expression).__name__}"
    )

# ============================================================
# FILTER EXPRESSION EDITOR
# ============================================================

class FilterExpressionEditor(QtWidgets.QWidget):
    """
    Visual editor for FilterExpression trees.

    Supports:

        Filter A

        Filter A AND Filter B

        Filter A OR Filter B

        Filter A AND (Filter B OR Filter C)

    The widget does not evaluate filters.

    It only manages and exposes the expression tree.
    """

    expressionChanged = QtCore.pyqtSignal(object)
    clearHistory = QtCore.pyqtSignal()
    showAvailableFilters = QtCore.pyqtSignal(bool)
    showExporter = QtCore.pyqtSignal(bool)
    filteredVisibility = QtCore.pyqtSignal(bool)

    def __init__(
        self,
        filter_manager,
        parent=None,
        expression=None,
    ):
        super().__init__(parent)

        self.filters = filter_manager
        self.expression = expression
        self._expression_history = []
        self._max_history = 50
        self.show_available_filters=False
        self.show_exporter = False
        self.icons = Icons()
        
        self._build_ui()
        self.history_popup = OptionPopup(
            target_edit=self.text_editor,
            parent=self,
        )
        self._connect_signals()

        self.set_expression(expression)

    # ---------------------------------------------------------
    # UI
    # ---------------------------------------------------------

    def _build_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)

        self.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Minimum
        )

        # -----------------------------------------------------
        # Expression input
        # -----------------------------------------------------

        input_layout = QtWidgets.QHBoxLayout()

        self.show_filters_button = QtWidgets.QToolButton()
        self.show_filters_button.setText("Filters")
        self.show_filters_button.setIcon(self.icons.icon("filter", "blue"))
        self.show_filters_button.setToolTip(
            "Manage Available filters"
        )

        self.expression_label = QtWidgets.QLabel(
            "Filter expression:")

        self.text_editor = QtWidgets.QPlainTextEdit()

        self.text_editor.setPlaceholderText(
            "Enter expression: f1 && (f2 || f3)"
        )

        self.text_editor.setMaximumHeight(40)

        self.expression_highlighter = FilterExpressionHighlighter(
            self.text_editor.document(),
            self.filters,
            self,
        )

        #self.parse_button = QtWidgets.QPushButton("Build")
        self.parse_button = QtWidgets.QToolButton()
        self.parse_button.setText("Build")
        self.parse_button.setIcon(self.icons.icon("paper airplane solid","#1c71d8",))
        self.parse_button.setToolTip(
            "Build filter expression"
        )

        self.history_button = QtWidgets.QToolButton()
        self.history_button.setText("History")
        self.history_button.setIcon(self.icons.icon("archive box arrow down", "#ff7800"))
        
        self.history_button.setToolTip(
            "Load a previous expression"
        )
        self.exporter_button = QtWidgets.QToolButton()
        self.exporter_button.setText("Export")
        self.exporter_button.setIcon(self.icons.icon("chevron double down solid", "#ff7800"))
        self.exporter_button.setToolTip(
            "Export/Import filters and history"
        )
        
        input_layout.addWidget(self.show_filters_button)
        input_layout.addWidget(self.expression_label)
        input_layout.addWidget(self.text_editor, 1)
        input_layout.addWidget(self.parse_button)
        input_layout.addWidget(self.history_button)
        input_layout.addWidget(self.exporter_button)

        layout.addLayout(input_layout)

        # -----------------------------------------------------
        # Validation
        # -----------------------------------------------------

        validation_layout = QtWidgets.QHBoxLayout()

        self.validation_label = QtWidgets.QLabel(
            "Enter a filter expression."
        )

        self.validation_label.setTextFormat(
            QtCore.Qt.TextFormat.RichText
        )

        self.show_expression_tree_checkbox = QtWidgets.QCheckBox("Expression tree")
        self.show_expression_tree_checkbox.setIcon(self.icons.icon("numbered list", "#1c71d8"))
        self.show_expression_tree_checkbox.setChecked(False)

        self.visibility_checkbox = QtWidgets.QCheckBox("Hide Filtered")
        self.visibility_checkbox.setChecked(False)
        self.visibility_checkbox.setIcon(self.icons.icon("eye solid", "#1c71d8"))
        self.visibility_checkbox.setToolTip("Visibility of filtered items")

        validation_layout.addWidget(self.visibility_checkbox)
        validation_layout.addWidget(self.validation_label,1)
        validation_layout.addWidget(self.show_expression_tree_checkbox)
        
        self.clear_history_button = QtWidgets.QToolButton()
        self.clear_history_button.setText("Clear")
        self.clear_history_button.setIcon(self.icons.icon("archive box x mark", "#ff0800"))
        
        self.clear_history_button.setToolTip(
            "Clear history"
        )
        validation_layout.addWidget(self.clear_history_button)

        layout.addLayout(validation_layout)

        # -----------------------------------------------------
        # Expression tree
        # -----------------------------------------------------

        self.tree = QtWidgets.QTreeWidget()
        self.tree.setHeaderLabels([
            "Expression",
            "Status",
        ])

        self.tree.setColumnWidth(0, 350)
        self.tree.setAlternatingRowColors(True)
        self.tree.setRootIsDecorated(True)

        # Don't allow the tree to impose a large minimum height
        self.tree.setMinimumHeight(0)

        self.tree.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Expanding
        )

        layout.addWidget(self.tree, 1)

        layout.setStretch(0, 0)  # Expression input
        layout.setStretch(1, 0)  # Validation
        layout.setStretch(2, 1)  # Tree

        # Initially hidden
        self.tree.setVisible(False)

    # ---------------------------------------------------------
    # Signals
    # ---------------------------------------------------------

    def _connect_signals(self):

        self.parse_button.clicked.connect(
            self.parse_text_expression
        )

        self.text_editor.installEventFilter(self)

        self.show_expression_tree_checkbox.toggled.connect(
            self._toggle_expression_tree
        )

        self.visibility_checkbox.toggled.connect(
            self._toggle_filtered_visibility
        )

        self.history_button.clicked.connect(
            self._show_history
        )

        self.exporter_button.clicked.connect(
            self._show_exporter
        )

        self.show_filters_button.clicked.connect(
            self._show_available_filters
        )

        self.clear_history_button.clicked.connect(
            self._clear_history
        )

        self.history_popup.optionSelected.connect(
            self._history_selected
        )

    def eventFilter(self, obj, event):

        if obj is self.text_editor:

            if event.type() == QtCore.QEvent.Type.KeyPress:

                key = event.key()
                modifiers = event.modifiers()

                # --------------------------------
                # TAB: Autocomplete
                # --------------------------------
                if key == QtCore.Qt.Key.Key_Tab:

                    if not modifiers:
                        self._autocomplete()
                        return True

                # --------------------------------
                # ENTER: Build expression
                # --------------------------------
                if key in (
                    QtCore.Qt.Key.Key_Return,
                    QtCore.Qt.Key.Key_Enter,
                ):

                    self.parse_text_expression()
                    return True

        return super().eventFilter(obj, event)
    # ---------------------------------------------------------
    # Expression -> UI
    # ---------------------------------------------------------

    def set_expression(self, expression):
        self.expression = expression

        self.tree.clear()
        if expression is not None:
            item = self._expression_to_item(expression)
            self.tree.addTopLevelItem(item)
            self.tree.expandAll()

        self.text_editor.blockSignals(True)

        self.text_editor.setPlainText(
            self._expression_to_text(expression)
        )

        self.text_editor.blockSignals(False)

    def _expression_to_item(self, expression):

        if isinstance(expression, FilterNode):

            node_filter = self.filters.get_filter(
                expression.filter_id
            )

            if node_filter is None:
                name = expression.filter_id
                status = "Missing"

            else:
                name = (
                    f"{node_filter.name} "
                    f"[{node_filter.id}]"
                )

                status = (
                    "Enabled"
                    if node_filter.enabled
                    else "Disabled"
                )

            item = QtWidgets.QTreeWidgetItem(
                [name, status]
            )

            item.setData(
                0,
                QtCore.Qt.ItemDataRole.UserRole,
                ("FILTER", expression.filter_id),
            )

            if status != "Enabled":
                item.setForeground(
                    1,
                    QtGui.QBrush(
                        QtGui.QColor("gray")
                    ),
                )

            return item

        if isinstance(expression, AndNode):
            kind = "AND"
            label = "AND  ( && )"

        elif isinstance(expression, OrNode):
            kind = "OR"
            label = "OR  ( || )"

        else:
            raise TypeError(
                f"Unknown expression: {type(expression).__name__}"
            )

        item = QtWidgets.QTreeWidgetItem(
            [label, "Group"]
        )

        item.setData(
            0,
            QtCore.Qt.ItemDataRole.UserRole,
            (kind, None),
        )

        for child in expression.children:

            item.addChild(
                self._expression_to_item(child)
            )

        return item

    # ---------------------------------------------------------
    # UI -> Expression
    # ---------------------------------------------------------

    def get_expression(self):
        expressions = []
        for index in range(self.tree.topLevelItemCount()):
            expression = self._item_to_expression(
                self.tree.topLevelItem(index)
            )

            if expression is not None:
                expressions.append(expression)

        if not expressions:
            return None

        if len(expressions) == 1:
            return expressions[0]

        return AndNode(expressions)

    def _item_to_expression(self, item):

        data = item.data(
            0,
            QtCore.Qt.ItemDataRole.UserRole,
        )

        if not data:
            raise ValueError("Invalid expression item.")

        kind, filter_id = data

        if kind == "FILTER":

            if not self.filters.has_filter(filter_id):
                
                return None
                raise ValueError(
                    f"Unknown filter: {filter_id!r}"
                )

            return FilterNode(filter_id)

        children = []

        for index in range(item.childCount()):
            child = self._item_to_expression(
                item.child(index)
            )
            if child is not None:
                children.append(child)

        if not children:
            return None

        if kind == "AND":
            return AndNode(children)

        if kind == "OR":
            return OrNode(children)

        raise ValueError(
            f"Unknown expression operation: {kind}"
        )

    # ---------------------------------------------------------
    # Add filter
    # ---------------------------------------------------------

    def add_filter(self, filter_id):

        node_filter = self.filters.get_filter(filter_id)

        if node_filter is None:
            raise ValueError(
                f"Unknown filter: {filter_id!r}"
            )

        item = QtWidgets.QTreeWidgetItem([
            f"{node_filter.name} [{filter_id}]",
            "Enabled" if node_filter.enabled else "Disabled",
        ])

        item.setData(
            0,
            QtCore.Qt.ItemDataRole.UserRole,
            ("FILTER", filter_id),
        )

        self._insert_item(item)

    # ---------------------------------------------------------
    # Add logical group
    # ---------------------------------------------------------

    def add_group(self, operator="AND"):

        if operator not in ("AND", "OR"):
            raise ValueError(
                f"Invalid logical operator: {operator}"
            )

        label = (
            "AND  ( && )"
            if operator == "AND"
            else "OR  ( || )"
        )

        item = QtWidgets.QTreeWidgetItem(
            [label, "Group"]
        )

        item.setData(
            0,
            QtCore.Qt.ItemDataRole.UserRole,
            (operator, None),
        )

        self._insert_item(item)

    # ---------------------------------------------------------
    # Insert item
    # ---------------------------------------------------------

    def _insert_item(self, item):

        selected = self.tree.currentItem()

        if selected is None:

            self.tree.addTopLevelItem(item)

        elif selected.parent() is not None:

            parent = selected.parent()

            parent.insertChild(
                parent.indexOfChild(selected) + 1,
                item,
            )

        else:

            self.tree.insertTopLevelItem(
                self.tree.indexOfTopLevelItem(selected) + 1,
                item,
            )

        self.tree.setCurrentItem(item)

        item.setExpanded(True)

        self._notify_changed()

    # ---------------------------------------------------------
    # Remove
    # ---------------------------------------------------------

    def remove_selected(self):

        item = self.tree.currentItem()

        if item is None:
            return

        parent = item.parent()

        if parent:

            parent.removeChild(item)

        else:

            index = self.tree.indexOfTopLevelItem(item)

            self.tree.takeTopLevelItem(index)

        self._notify_changed()

    # ---------------------------------------------------------
    # Move
    # ---------------------------------------------------------

    def move_selected(self, direction):

        item = self.tree.currentItem()

        if item is None:
            return

        parent = item.parent()

        if parent is None:

            index = self.tree.indexOfTopLevelItem(item)
            count = self.tree.topLevelItemCount()

        else:

            index = parent.indexOfChild(item)
            count = parent.childCount()

        new_index = index + direction

        if not 0 <= new_index < count:
            return

        if parent is None:

            self.tree.takeTopLevelItem(index)

            self.tree.insertTopLevelItem(
                new_index,
                item,
            )

        else:

            parent.takeChild(index)

            parent.insertChild(
                new_index,
                item,
            )

        self.tree.setCurrentItem(item)

        self._notify_changed()

    # ---------------------------------------------------------
    # Group selected items
    # ---------------------------------------------------------

    def group_selected(self):

        items = self.tree.selectedItems()

        if len(items) < 2:
            return

        parent = items[0].parent()

        if any(item.parent() is not parent for item in items):
            return

        indexes = sorted(
            (
                parent.indexOfChild(item)
                if parent
                else self.tree.indexOfTopLevelItem(item)
            )
            for item in items
        )

        if indexes != list(
            range(indexes[0], indexes[-1] + 1)
        ):
            return

        group = QtWidgets.QTreeWidgetItem(
            ["AND  ( && )", "Group"]
        )

        group.setData(
            0,
            QtCore.Qt.ItemDataRole.UserRole,
            ("AND", None),
        )

        if parent:

            parent.insertChild(indexes[0], group)

            for item in items:
                index = parent.indexOfChild(item)
                parent.takeChild(index)
                group.addChild(item)

        else:

            self.tree.insertTopLevelItem(
                indexes[0],
                group,
            )

            for item in items:
                index = self.tree.indexOfTopLevelItem(item)
                self.tree.takeTopLevelItem(index)
                group.addChild(item)

        group.setExpanded(True)

        self.tree.setCurrentItem(group)

        self._notify_changed()

    # ---------------------------------------------------------
    # Text editor
    # ---------------------------------------------------------
    def parse_text_expression(self):

        expression_text = self.text_editor.toPlainText().strip()

        if not expression_text:
            self.clear()
            return

        try:
            expression = parse_filter_expression(
                expression_text
            )

            validate_filter_expression(
                expression,
                self.filters,
            )

            self.set_expression(expression)

            self._add_expression_history(expression_text)

            self._notify_changed()

            self.validation_label.setText(
                "✓ Valid expression"
            )

        except (ValueError, TypeError) as exc:

            self.validation_label.setText(
                f"⚠ {exc}"
            )

            QtWidgets.QMessageBox.warning(
                self,
                "Invalid expression",
                str(exc),
            )
    
    def _expression_to_text(self, expression):

        if expression is None:
            return ""

        if isinstance(expression, FilterNode):
            return expression.filter_id

        if isinstance(expression, AndNode):

            return " && ".join(
                f"({self._expression_to_text(child)})"
                if isinstance(child, OrNode)
                else self._expression_to_text(child)
                for child in expression.children
            )

        if isinstance(expression, OrNode):

            return " || ".join(
                self._expression_to_text(child)
                for child in expression.children
            )

        raise TypeError(
            f"Unknown expression: {type(expression).__name__}"
        )
    # ---------------------------------------------------------
    # Context menu
    # ---------------------------------------------------------

    def _show_context_menu(self, position):

        item = self.tree.itemAt(position)

        if item is None:
            return

        menu = QtWidgets.QMenu(self)

        add_and = menu.addAction("Add AND group")
        add_or = menu.addAction("Add OR group")

        menu.addSeparator()

        group = menu.addAction("Group selected items")

        menu.addSeparator()

        remove = menu.addAction("Remove")

        action = menu.exec(
            self.tree.viewport().mapToGlobal(position)
        )

        if action == add_and:
            self.add_group("AND")

        elif action == add_or:
            self.add_group("OR")

        elif action == group:
            self.group_selected()

        elif action == remove:
            self.remove_selected()

    # ---------------------------------------------------------
    # Clear
    # ---------------------------------------------------------

    def clear(self):

        self.tree.clear()

        self.expression = None

        self._notify_changed()

    # ---------------------------------------------------------
    # Notifications
    # ---------------------------------------------------------

    def _notify_changed(self):

        try:
            self.expression = self.get_expression()

        except (ValueError, TypeError):
            self.expression = None

        self.expressionChanged.emit(
            self.expression
        )

    # ---------------------------------------------------------
    # Public API
    # ---------------------------------------------------------

    def refresh(self):
        """
        Refresh filter names and enabled/disabled states
        without changing the expression structure.
        """

        self.set_expression(self.get_expression())

    def set_filter_manager(self, filter_manager):

        self.filters = filter_manager

        self.refresh()

    def validate(self):

        try:
            expression = self.get_expression()

            self.filters._validate_expression(expression)

            return True, ""

        except (ValueError, TypeError) as exc:

            return False, str(exc)
    
    # ---------------------------------------------------------
    # History
    # ---------------------------------------------------------
    
    def _history_selected(self, expression):

        self.history_popup.hide()

        if not expression:
            return

        self.text_editor.setPlainText(expression)

        # Move cursor to the end.
        cursor = self.text_editor.textCursor()
        cursor.movePosition(
            QtGui.QTextCursor.MoveOperation.End
        )
        self.text_editor.setTextCursor(cursor)

        # Automatically rebuild the expression.
        self.parse_text_expression()

        self.text_editor.setFocus()
    
    def _show_available_filters(self):
        self.show_available_filters = not self.show_available_filters
        color = "green" if self.show_available_filters else "blue"
        self.show_filters_button.setIcon(
            self.icons.icon("filter", color)
        )
        self.showAvailableFilters.emit(self.show_available_filters)
    
    def _clear_history(self):
        self._expression_history=[]
        self.clearHistory.emit()

    def _show_exporter(self):
        self.show_exporter = not self.show_exporter
        if self.show_exporter:
            self.exporter_button.setIcon(self.icons.icon("chevron double up solid", "#ff7800"))
        else:
            self.exporter_button.setIcon(self.icons.icon("chevron double down solid", "#ff7800"))
        self.showExporter.emit(self.show_exporter)

    def _toggle_filtered_visibility(self, checked):
        self.filteredVisibility.emit(checked)

    def _toggle_expression_tree(self, checked):
        self.tree.setVisible(checked)
        self.tree.setMinimumHeight(100 if checked else 0)
        self.layout().activate()
        self.updateGeometry()
        if self.parentWidget():
            self.parentWidget().updateGeometry()

    def _show_history(self):
        if not self._expression_history:
            return

        self.history_popup.clear()

        for expression in self._expression_history:
            self.history_popup.addItem(expression)

        self.history_popup.setMinimumWidth(
            max(
                self.history_button.width(),
                self.text_editor.width(),
            )
        )

        self.history_popup.setMaximumWidth(900)
        self.history_popup.adjustSize()

        pos = self.history_button.mapToGlobal(
            QtCore.QPoint(
                self.history_button.width()
                - self.history_popup.width(),
                self.history_button.height(),
            )
        )

        self.history_popup.move(pos)
        self.history_popup.show()
        self.history_popup.raise_()

        if self.history_popup.count() > 0:
            self.history_popup.setCurrentRow(0)

        self.history_popup.setFocus()
    
    def _add_expression_history(self, expression):

        expression = str(expression or "").strip()

        if not expression:
            return

        if expression in self._expression_history:
            self._expression_history.remove(expression)

        self._expression_history.insert(0, expression)

        self._expression_history = (
            self._expression_history[:self._max_history]
        )

    def _autocomplete(self):

        cursor = self.text_editor.textCursor()

        text = self.text_editor.toPlainText()
        pos = cursor.position()

        # Find current token boundaries.
        start = pos

        while start > 0 and (
            text[start - 1].isalnum()
            or text[start - 1] == "_"
        ):
            start -= 1

        end = pos

        while end < len(text) and (
            text[end].isalnum()
            or text[end] == "_"
        ):
            end += 1

        prefix = text[start:pos]

        if not prefix:
            return

        matches = [
            f.id
            for f in self.filters.get_filters()
            if f.id.lower().startswith(prefix.lower())
        ]

        if not matches:
            return

        replacement = matches[0]

        cursor.setPosition(start)
        cursor.setPosition(
            end,
            QtGui.QTextCursor.MoveMode.KeepAnchor
        )
        cursor.insertText(replacement)

        self.text_editor.setTextCursor(cursor)

class FilterExpressionHighlighter(QtGui.QSyntaxHighlighter):

    def __init__(self, document, filters, editor=None):
        super().__init__(document)

        self.filters = filters
        self.editor = editor

        self.refresh_formats()

    def refresh_formats(self):

        palette = (
            self.editor.palette()
            if self.editor is not None
            else QtWidgets.QApplication.palette()
        )

        dark = (
            palette.color(
                QtGui.QPalette.ColorRole.Window
            ).lightness() < 128
        ) or False

        # Keep the rest of your format initialization here.


        colors = {
            "valid": "#80d080" if dark else "#168020",
            "invalid": "#ff7070" if dark else "#cc2020",
            "disabled": "#e6c45c" if dark else "#a08000",
            "operator": "#55b8ff" if dark else "#0066bb",
            "parenthesis": "#d58aff" if dark else "#8030aa",
        }

        self.formats = {}

        for key, color in colors.items():

            fmt = QtGui.QTextCharFormat()
            fmt.setForeground(QtGui.QColor(color))

            if key == "operator":
                fmt.setFontWeight(
                    QtGui.QFont.Weight.Bold
                )

            self.formats[key] = fmt

        self.rehighlight()

    def highlightBlock(self, text):

        # Logical operators
        for match in re.finditer(r"&&|\|\|", text):

            self.setFormat(
                match.start(),
                len(match.group()),
                self.formats["operator"],
            )

        # Parentheses
        for match in re.finditer(r"[()]", text):

            self.setFormat(
                match.start(),
                1,
                self.formats["parenthesis"],
            )

        # Filter IDs
        for match in re.finditer(
            r"[A-Za-z_][A-Za-z0-9_]*",
            text,
        ):

            filter_id = match.group()

            node_filter = self.filters.get_filter(
                filter_id
            )

            if node_filter is None:
                fmt = self.formats["invalid"]

            elif not node_filter.enabled:
                fmt = self.formats["disabled"]

            else:
                fmt = self.formats["valid"]

            self.setFormat(
                match.start(),
                len(filter_id),
                fmt,
            )

# '''
# How the dialog will use it

# In class_filter_expression_dialog.py, we can now replace its duplicated QTreeWidget and editing methods with:
# python

# from widgets.class_filter_expression_editor import (
#     FilterExpressionEditor
# )

# And in its constructor:
# python

# self.expression_editor = FilterExpressionEditor(
#     filter_manager=self.filters,
#     expression=expression,
# )

# expression_layout.addWidget(
#     self.expression_editor,
#     1,
# )

# The dialog can then retrieve the result using:
# python

# expression = self.expression_editor.get_expression()

# One architectural detail worth noting: this is a first implementation of the visual editor. The current root-level implicit AND and the requirement for homogeneous groups are temporary limitations. Before relying on it for complex expressions, I'd improve the tree model so mixed expressions are always represented explicitly.

# That will make expressions such as f1 && (f2 || f3) unambiguous and preserve their exact structure when edited and reloaded. 😁
# '''