# class_filter_widget.py

# widgets/
# │
# ├── class_filter_widget.py
# │   Main widget: TreeFilterWidget
# │   - Filter list
# │   - Add / Edit / Remove
# │   - Enable / Disable
# │   - Expression input
# │   - Expression validation
# │   - Expression history
# │   - Apply / Clear
# │
# ├── class_filter_editor_dialog.py
# │   FilterEditorDialog
# │   - Filter ID
# │   - Filter name
# │   - Filter type
# │   - Value editor
# │   - Validation
# │
# └── class_filter_expression_editor.py
#     FilterExpressionEditor
#     - Logical expression input
#     - Filter ID autocomplete
#     - Parenthesis matching
#     - Syntax highlighting
#     - Validation feedback
#     - Expression history

import sys
import re
import json
import logging

from PyQt6 import QtCore, QtGui, QtWidgets
from dataclasses import dataclass
from typing import Any

from controllers.class_tree_node_manager import TreeNode, TreeManager


from models.class_filter_data import FilterData

from controllers.class_node_filter_manager import (
    NodeFilter,
    NodeFilterManager,
    FilterNode,
    AndNode,
    OrNode,
    FilterExpression,
    TreeFilterHelper,
)

from widgets.class_filter_editor_dialog import (
    FilterEditorDialog,
    FilterDefinition,
)

from widgets.class_filter_expression_editor import (
    FilterExpressionEditor,
    parse_filter_expression,
    validate_filter_expression,
)


# ============================================================
# TREE FILTER WIDGET
# ============================================================

#Automatic helper creation:
# widget = TreeFilterWidget(
#     fmap=fmap,
#     tree_manager=tree_manager,
# )

# Externally created helper:
# python

# filters = NodeFilterManager()

# helper = TreeFilterHelper(
#     fmap,
#     tree_manager,
#     filter_manager=filters,
# )

# widget = TreeFilterWidget(
#     filter_manager=filters,
#     filter_helper=helper,
# )

class TreeFilterWidget(QtWidgets.QWidget):
    """
    Main GUI for managing TreeNode filters.

    Responsibilities:
        - Display available filters.
        - Add, edit and remove filters.
        - Enable / disable filters.
        - Edit logical filter expressions.
        - Validate expressions.
        - Maintain expression history.
        - Apply filters to TreeNodes.

    Actual filtering is delegated to TreeFilterHelper.
    """

    filtersChanged = QtCore.pyqtSignal()
    applyRequested = QtCore.pyqtSignal()
    expressionChanged = QtCore.pyqtSignal(object)
    validationChanged = QtCore.pyqtSignal(bool, str)

    def __init__(
        self,
        filter_manager=None,
        filter_helper=None,
        fmap=None,
        tree_manager=None,
        parent=None,
    ):
        super().__init__(parent)

        self.fmap = fmap
        self.filter_helper = filter_helper

        # -------------------------------------------------
        # Filter manager
        # -------------------------------------------------

        if filter_manager is not None:

            self.filters = filter_manager

        elif filter_helper is not None:

            self.filters = filter_helper.filters

        else:

            self.filters = NodeFilterManager()

        # -------------------------------------------------
        # Helper
        # -------------------------------------------------

        if self.filter_helper is None and (
            fmap is not None or tree_manager is not None
        ):
            self.filter_helper = TreeFilterHelper(
                fmap=fmap,
                tree_manager=tree_manager,
                filter_manager=self.filters,
            )

        # -------------------------------------------------
        # Consistency check
        # -------------------------------------------------

        if (
            self.filter_helper is not None
            and self.filter_helper.filters is not self.filters
        ):
            raise ValueError(
                "TreeFilterWidget and TreeFilterHelper "
                "must share the same NodeFilterManager."
            )

        # -------------------------------------------------
        # Expression state
        # -------------------------------------------------

        self._expression = ""
        self._expression_tree = None
        self._expression_valid = False
        self._expression_error = ""

        self._expression_history = []
        self._current_expression = None
        self._max_history = 50

        self._updating = False

        # -------------------------------------------------
        # UI initialization
        # -------------------------------------------------

        self._build_ui()
        self._connect_signals()

        self.expression_editor.set_expression(
            self.filters.get_expression()
        )

        self.refresh_filters()
        self.validate_expression()

    # --------------------------------------------------------
    # BASIC PROPERTIES
    # --------------------------------------------------------

    @property
    def expression(self):
        return self._expression

    @property
    def is_expression_valid(self):
        return self._expression_valid

    @property
    def expression_error(self):
        return self._expression_error


    # ========================================================
    # SIGNAL CONNECTIONS
    # ========================================================
    
    def _connect_signals(self):
        # ----------------------------------------------------
        # Filter list
        # ----------------------------------------------------

        self.filter_list.itemSelectionChanged.connect(
            self._filter_selection_changed
        )

        self.filter_list.itemDoubleClicked.connect(
            self._edit_selected_filter
        )

        # ----------------------------------------------------
        # Filter buttons
        # ----------------------------------------------------

        self.add_button.clicked.connect(
            self._add_filter
        )

        self.edit_button.clicked.connect(
            self._edit_selected_filter
        )

        self.remove_button.clicked.connect(
            self._remove_selected_filter
        )

        self.enable_button.clicked.connect(
            self._toggle_selected_filter
        )

        # ----------------------------------------------------
        # Expression editor
        # ----------------------------------------------------

        self.expression_editor.expressionChanged.connect(
            self._on_expression_changed
        )

        # ----------------------------------------------------
        # History
        # ----------------------------------------------------

        self.history_button.clicked.connect(
            self._load_expression_history
        )

        self.clear_history_button.clicked.connect(
            self._clear_expression_history
        )

        # ----------------------------------------------------
        # Apply / Clear
        # ----------------------------------------------------

        self.apply_button.clicked.connect(
            self._apply_filters
        )

        self.clear_button.clicked.connect(
            self._clear_filters
        )

    # ============================================================
    # FILTER SELECTION
    # ============================================================

    def _get_selected_filter(self):

        item = self.filter_list.currentItem()

        if item is None:
            return None

        filter_id = item.data(
            QtCore.Qt.ItemDataRole.UserRole
        )

        return self.filters.get_filter(filter_id)


    def _filter_selection_changed(self):

        node_filter = self._get_selected_filter()

        selected = node_filter is not None

        self.edit_button.setEnabled(selected)
        self.remove_button.setEnabled(selected)
        self.enable_button.setEnabled(selected)

        if selected:

            self.enable_button.setText(
                "Disable" if node_filter.enabled else "Enable"
            )
    # ============================================================
    # REFRESH FILTER LIST
    # ============================================================

    def refresh_filters(self):

        current_filter = self._get_selected_filter()

        current_id = (
            current_filter.id
            if current_filter
            else None
        )

        self.filter_list.clear()

        for node_filter in self.filters.get_filters():

            status = (
                "✓"
                if node_filter.enabled
                else "○"
            )

            item = QtWidgets.QListWidgetItem(
                f"{status}  {node_filter.name} [{node_filter.id}]"
            )

            item.setData(
                QtCore.Qt.ItemDataRole.UserRole,
                node_filter.id
            )

            if not node_filter.enabled:
                item.setForeground(
                    QtGui.QBrush(QtGui.QColor("gray"))
                )

            self.filter_list.addItem(item)

            if node_filter.id == current_id:
                self.filter_list.setCurrentItem(item)

        self._filter_selection_changed()
    
    # ----------------------------------------------------
    # Predicate creation
    # ----------------------------------------------------

    def _create_predicate(self, filter_type):
        if self.filter_helper is None:
            raise RuntimeError(
                "TreeFilterHelper is required to create predicates."
            )

        predicate = self.filter_helper.get_predicate(filter_type)

        if predicate is None:
            raise ValueError(
                f"Unknown filter type: {filter_type!r}"
            )

        return predicate

    # ----------------------------------------------------
    # Replace expression filter ID
    # ----------------------------------------------------

    def _replace_expression_filter_id(self, old_id, new_id):
        """
        Replace an expression filter ID.
        """
        for filter_item in self.filters:
            if filter_item.get("id") == old_id:
                filter_item["id"] = new_id
                return True

        return False

    # ----------------------------------------------------
    # Remove expression filter
    # ----------------------------------------------------
    def _remove_expression_filter(self, filter_id):
        """
        Remove an expression filter by ID.
        """
        self.filters = [
            item for item in self.filters
            if item.get("id") != filter_id
        ]

        self.refresh_expression_editor()


    # ----------------------------------------------------
    # Refresh expression editor
    # ----------------------------------------------------

    def refresh_expression_editor(self):
        self.expression_editor.refresh()

        self._current_expression = (
            self.expression_editor.get_expression()
        )

        self.validate_expression()

    # def refresh_expression_editor(self):
    #     """
    #     Refresh the expression editor using the active filters.
    #     """
    #     expressions = []

    #     for filter_item in self.filters:
    #         expression = filter_item.get("expression")

    #         if expression:
    #             expressions.append(expression)

    #     combined_expression = "\nAND\n".join(expressions)

    #     self.expression_editor.blockSignals(True)

    #     self.expression_editor.setPlainText(
    #         combined_expression
    #     )

    #     self.expression_editor.blockSignals(False)
    
    # ============================================================
    # ADD FILTER
    # ============================================================

    def _add_filter(self):

        filter_types = (
            self.filter_helper.get_filter_types()
            if self.filter_helper is not None
            else {}
        )

        dialog = FilterEditorDialog(
            filter_types=filter_types,
            parent=self,
        )

        if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return

        definition = dialog.get_definition()

        try:

            filter_data = FilterData(
                id=definition.id,
                name=definition.name,
                filter_type=definition.filter_type,
                value=definition.value,
                enabled=definition.enabled,
                description=definition.description,
            )

            # Predicate is assigned by the filter factory.
            # We will implement that separately.
            filter_data.predicate = self._create_predicate(
                filter_data.filter_type
            )

            self.filters.add_filter(filter_data)

        except (ValueError, TypeError) as exc:

            QtWidgets.QMessageBox.warning(
                self,
                "Cannot add filter",
                str(exc),
            )

            return

        self.refresh_filters()

        self.filter_list.setCurrentRow(
            self.filter_list.count() - 1
        )

        self.filtersChanged.emit()

        self.validate_expression()

    # ============================================================
    # EDIT FILTER
    # ============================================================

    def _edit_selected_filter(self):

        node_filter = self._get_selected_filter()

        if node_filter is None:
            return

        old_id = node_filter.id

        definition = FilterDefinition(
            id=node_filter.id,
            name=node_filter.name,
            filter_type=node_filter.filter_type,
            value=node_filter.value,
            enabled=node_filter.enabled,
            description=node_filter.description,
        )

        filter_types = (
            self.filter_helper.get_filter_types()
            if self.filter_helper is not None
            else {}
        )

        dialog = FilterEditorDialog(
            definition=definition,
            filter_types=filter_types,
            parent=self,
        )

        if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return

        updated = dialog.get_definition()

        try:

            # Validate the new ID.
            if updated.id != old_id:

                if self.filters.has_filter(updated.id):
                    raise ValueError(
                        f"Filter ID already exists: {updated.id}"
                    )

            # Update the existing object.

            # node_filter.name = updated.name
            # node_filter.filter_type = updated.filter_type
            # node_filter.set_value(updated.value)
            # node_filter.enabled = updated.enabled
            # node_filter.description = updated.description
            # Update predicate if filter type changed.
            # if node_filter.filter_type != updated.filter_type:
            #     node_filter.predicate = self._create_predicate(
            #         updated.filter_type
            #     )

            old_type = node_filter.filter_type
            node_filter.name = updated.name
            node_filter.filter_type = updated.filter_type

            node_filter.set_value(updated.value)

            node_filter.enabled = updated.enabled
            node_filter.description = updated.description

            if old_type != updated.filter_type:
                node_filter.predicate = self._create_predicate(
                    updated.filter_type
                )

            # Update ID and expression references.
            if updated.id != old_id:

                self.filters.set_id(
                    old_id,
                    updated.id,
                )

                self._replace_expression_filter_id(
                    self.expression_editor.expression,
                    old_id,
                    updated.id,
                )

        except (ValueError, TypeError) as exc:

            QtWidgets.QMessageBox.warning(
                self,
                "Cannot edit filter",
                str(exc),
            )

            return

        self.refresh_filters()

        self.refresh_expression_editor()

        self.filtersChanged.emit()

        self.validate_expression()

    # ============================================================
    # REMOVE FILTER
    # ============================================================

    def _remove_selected_filter(self):

        node_filter = self._get_selected_filter()

        if node_filter is None:
            return

        answer = QtWidgets.QMessageBox.question(
            self,
            "Remove filter",
            f"Remove filter '{node_filter.name}'?",
            QtWidgets.QMessageBox.StandardButton.Yes
            |
            QtWidgets.QMessageBox.StandardButton.No,
            QtWidgets.QMessageBox.StandardButton.No,
        )

        if answer != QtWidgets.QMessageBox.StandardButton.Yes:
            return

        filter_id = node_filter.id

        self.filters.remove_filter(filter_id)

        self._remove_expression_filter(
            self.expression_editor.expression,
            filter_id,
        )

        self.refresh_expression_editor()
        self.refresh_filters()

        self.filtersChanged.emit()

        self.validate_expression()

    # ============================================================
    # TOGGLE FILTER
    # ============================================================

    def _toggle_selected_filter(self):

        node_filter = self._get_selected_filter()

        if node_filter is None:
            return

        node_filter.enabled = not node_filter.enabled

        self.refresh_filters()

        self.refresh_expression_editor()

        self.filtersChanged.emit()

        self.validate_expression()

    # ============================================================
    # REPLACE FILTER ID IN EXPRESSION
    # ============================================================

    def _replace_expression_filter_id(
        self,
        expression,
        old_id,
        new_id,
    ):
        if expression is None:
            return None

        if isinstance(expression, FilterNode):

            if expression.filter_id == old_id:
                return FilterNode(new_id)

            return expression

        if isinstance(expression, AndNode):
            return AndNode([
                self._replace_expression_filter_id(
                    child, old_id, new_id
                )
                for child in expression.children
            ])

        if isinstance(expression, OrNode):
            return OrNode([
                self._replace_expression_filter_id(
                    child, old_id, new_id
                )
                for child in expression.children
            ])

        raise TypeError(
            f"Unknown expression type: {type(expression).__name__}"
        )
    
    # ============================================================
    # REMOVE FILTER FROM EXPRESSION
    # ============================================================

    def _remove_expression_filter(self, expression, filter_id):
        if expression is None:
            return None

        if isinstance(expression, FilterNode):
            if expression.filter_id == filter_id:
                return None
            return expression

        if isinstance(expression, (AndNode, OrNode)):
            children = []
            for child in expression.children:
                updated = self._remove_expression_filter(
                    child,
                    filter_id,
                )
                if updated is not None:
                    children.append(updated)

            if not children:
                return None

            if len(children) == 1:
                return children[0]

            if isinstance(expression, AndNode):
                return AndNode(children)

            return OrNode(children)

        raise TypeError(
            f"Unknown expression type: {type(expression).__name__}"
        )

    # ============================================================
    # REFRESH EXPRESSION EDITOR
    # ============================================================

    def refresh_expression_editor(self):
        expression = self.expression_editor.expression
        self.expression_editor.set_expression(expression)
        self._current_expression = expression
        self.validate_expression()

    # ============================================================
    # EXPRESSION CHANGED
    # ============================================================
    
    def _on_expression_changed(self, expression):
        self._current_expression = expression
        self.filters.set_expression(expression)
        self.validate_expression()

    # ============================================================
    # HISTORY
    # ============================================================
    def _load_expression_history(self):
        index = self.history_combo.currentIndex()
        if index < 0:
            return
        expression = self.history_combo.currentData()
        if expression is None:
            return
        self.expression_editor.set_expression(expression)
        self._current_expression = expression
        self.validate_expression()
        self.expressionChanged.emit(expression)
    
    def _clear_expression_history(self):
        self._expression_history.clear()
        self._current_expression = None
        self.history_combo.clear()

    def _apply_filters(self):
        if not self.validate_expression():
            return
        expression = self.expression_editor.get_expression()
        try:
            self.filters.set_expression(expression)
        except (ValueError, TypeError) as exc:
            QtWidgets.QMessageBox.warning(
                self, "Invalid filter expression", str(exc))
            return

        # Store expression in history.
        self._add_expression_history(expression)

        self.applyRequested.emit()
    
    def _add_expression_history(self, expression):

        if expression is None:
            return
        # Avoid duplicates.
        if expression in self._expression_history:
            self._expression_history.remove(expression)

        self._expression_history.insert(0, expression)
        # Limit history.
        self._expression_history = (
            self._expression_history[:self._max_history]
        )

        self.history_combo.clear()
        for item in self._expression_history:

            self.history_combo.addItem(
                str(item),
                item,
            )

    def _clear_filters(self):
        self.expression_editor.clear()

        self.filters.clear_expression()

        self._expression = ""
        self._expression_tree = None
        self._expression_valid = False
        self._expression_error = ""

        self.expression_status.setText(
            "○ No expression defined. All nodes are visible."
        )

        self.apply_button.setEnabled(False)

        self.expressionChanged.emit(None)

        self.filtersChanged.emit()
        self.applyRequested.emit()

    # ============================================================
    # VALIDATE EXPRESSION
    # ============================================================

    def validate_expression(self):
        expression = self.expression_editor.get_expression()
        if expression is None:
            self.expression_status.setText(
                "No expression defined. All nodes are visible."
            )
            self.apply_button.setEnabled(True)

            return True

        try:
            self.filters._validate_expression(expression)

            self.expression_status.setText(
                "✓ Expression is valid."
            )
            self.apply_button.setEnabled(True)

            return True

        except (ValueError, TypeError) as exc:
            self.expression_status.setText(
                f"⚠ Invalid expression: {exc}"
            )
            self.apply_button.setEnabled(False)
            return False




    # ========================================================
    # UI CONSTRUCTION
    # ========================================================

    def _build_ui(self):

        main_layout = QtWidgets.QVBoxLayout(self)

        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(6)

        # ----------------------------------------------------
        # Filter section
        # ----------------------------------------------------

        filter_group = QtWidgets.QGroupBox("Available Filters")

        filter_layout = QtWidgets.QVBoxLayout(filter_group)

        self.filter_list = QtWidgets.QListWidget()

        self.filter_list.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.SingleSelection
        )

        self.filter_list.setAlternatingRowColors(True)

        filter_layout.addWidget(self.filter_list)

        # ----------------------------------------------------
        # Filter buttons
        # ----------------------------------------------------

        button_layout = QtWidgets.QHBoxLayout()

        self.add_button = QtWidgets.QPushButton("＋ Add")
        self.edit_button = QtWidgets.QPushButton("✎ Edit")
        self.remove_button = QtWidgets.QPushButton("− Remove")

        self.enable_button = QtWidgets.QPushButton("Disable")

        button_layout.addWidget(self.add_button)
        button_layout.addWidget(self.edit_button)
        button_layout.addWidget(self.remove_button)
        button_layout.addWidget(self.enable_button)

        filter_layout.addLayout(button_layout)

        main_layout.addWidget(filter_group)

        # ----------------------------------------------------
        # Expression editor
        # ----------------------------------------------------

        expression_group = QtWidgets.QGroupBox(
            "Logical Expression"
        )

        expression_layout = QtWidgets.QVBoxLayout(
            expression_group
        )

        self.expression_editor = FilterExpressionEditor(
            filter_manager=self.filters,
            parent=self
        )

        expression_layout.addWidget(
            self.expression_editor
        )

        # ----------------------------------------------------
        # Expression validation
        # ----------------------------------------------------

        self.expression_status = QtWidgets.QLabel(
            "Enter a filter expression."
        )

        self.expression_status.setWordWrap(True)

        expression_layout.addWidget(
            self.expression_status
        )

        main_layout.addWidget(expression_group)

        # ----------------------------------------------------
        # Expression history
        # ----------------------------------------------------

        history_layout = QtWidgets.QHBoxLayout()

        history_layout.addWidget(
            QtWidgets.QLabel("Expression history:")
        )

        self.history_combo = QtWidgets.QComboBox()

        self.history_combo.setMinimumWidth(150)

        history_layout.addWidget(
            self.history_combo,
            1
        )

        self.history_button = QtWidgets.QPushButton(
            "Load"
        )

        self.clear_history_button = QtWidgets.QPushButton(
            "Clear"
        )

        history_layout.addWidget(self.history_button)
        history_layout.addWidget(self.clear_history_button)

        main_layout.addLayout(history_layout)

        # ----------------------------------------------------
        # Apply / Clear
        # ----------------------------------------------------

        action_layout = QtWidgets.QHBoxLayout()

        self.apply_button = QtWidgets.QPushButton(
            "Apply Filters"
        )

        self.clear_button = QtWidgets.QPushButton(
            "Clear Expression"
        )

        action_layout.addWidget(self.apply_button)
        action_layout.addWidget(self.clear_button)

        main_layout.addLayout(action_layout)

        # ----------------------------------------------------
        # Initial button state
        # ----------------------------------------------------

        self.edit_button.setEnabled(False)
        self.remove_button.setEnabled(False)
        self.enable_button.setEnabled(False)
        self.apply_button.setEnabled(False)

    
    # ========================================================
    # EXPRESSION VALIDATION
    # ========================================================

    # def validate_expression(self):

    #     expression = self.expression_editor.expression.strip()

    #     self._expression = expression

    #     if not expression:

    #         self._expression_tree = None
    #         self._expression_valid = False
    #         self._expression_error = "Expression is empty."

    #         self.expression_status.setText(
    #             "○ Enter a filter expression."
    #         )

    #         self.apply_button.setEnabled(False)

    #         return False

    #     try:

    #         tree = parse_filter_expression(expression)

    #         validate_filter_expression(
    #             tree,
    #             self.filters
    #         )

    #         self._expression_tree = tree
    #         self._expression_valid = True
    #         self._expression_error = ""

    #         self.expression_status.setText(
    #             "✓ Expression is valid."
    #         )

    #         self.apply_button.setEnabled(True)

    #         return True

    #     except Exception as exc:

    #         self._expression_tree = None
    #         self._expression_valid = False
    #         self._expression_error = str(exc)

    #         self.expression_status.setText(
    #             f"✗ {exc}"
    #         )

    #         self.apply_button.setEnabled(False)

    #         return False

    def validate_expression(self):
        expression = self.expression_editor.get_expression()
        self._expression = expression
        if expression is None:
            self._expression_tree = None
            self._expression_valid = True
            self._expression_error = ""

            self.expression_status.setText(
                "○ No expression defined. All nodes are visible."
            )
            self.apply_button.setEnabled(True)
            self.validationChanged.emit(True, "")
            return True

        try:

            self.filters._validate_expression(expression)

            self._expression_tree = expression
            self._expression_valid = True
            self._expression_error = ""

            self.expression_status.setText(
                "✓ Expression is valid."
            )

            self.apply_button.setEnabled(True)

            self.validationChanged.emit(True, "")

            return True

        except (ValueError, TypeError) as exc:

            self._expression_tree = None
            self._expression_valid = False
            self._expression_error = str(exc)

            self.expression_status.setText(
                f"✗ Invalid expression: {exc}"
            )

            self.apply_button.setEnabled(False)

            self.validationChanged.emit(False, str(exc))

            return False

    # ========================================================
    # FILTER LIST
    # ========================================================

    
    def refresh_filters(self):
        self.filter_list.clear()

        for node_filter in self.filters.get_filters():
            enabled = node_filter.enabled
            status = "●" if enabled else "○"
            item = QtWidgets.QListWidgetItem(
                f"{status}  {node_filter.id} — "
                f"{node_filter.name}"
            )

            item.setData(
                QtCore.Qt.ItemDataRole.UserRole,
                node_filter.id
            )

            if not enabled:
                item.setForeground(
                    QtGui.QBrush(
                        QtGui.QColor("#888888")
                    )
                )

            self.filter_list.addItem(item)

        self._filter_selection_changed()
    
    def matches(self, node:TreeNode):
        expression = self.expression_editor.get_expression()

        if expression is None:
            return True

        return self.filters._matches_expression(
            node,
            expression,
        )
    
    def set_expression(self, expression):

        if not expression:
            self.expression_editor.clear()
            self.filters.clear_expression()
            self.validate_expression()
            return
        tree = parse_filter_expression(expression)
        self.filters.set_expression(tree)
        self.expression_editor.set_expression(tree)
        self._current_expression = tree
        self.validate_expression()


