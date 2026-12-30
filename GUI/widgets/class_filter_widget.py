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

# FilterEditorDialog
#        |
#        v
#    FilterData
#        |
#        v
# _create_predicate(FilterData)
#        |
#        v
# TreeFilterHelper.get_predicate(FilterData)
#        |
#        v
#    predicate(node, value)
#        |
#        v
#     _match_field()
#        |
#        v
# TreeManager.set_node_attribute()
#        |
#        v
#    node.filtered

import sys, os
import re
import json
import logging

from pathlib import Path

from PyQt6 import QtCore, QtGui, QtWidgets
from dataclasses import dataclass
from typing import Any

from controllers.class_tree_node_manager import TreeNode, TreeManager
from functional.class_icons import *


from models.class_filter_data import FilterData
from widgets.class_file_dialogs import Dialogs
from class_file_manipulate import FileManipulate

FM=FileManipulate()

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
#     tree_manager=tree_manager,
# )

# Externally created helper:
# python

# filters = NodeFilterManager()

# helper = TreeFilterHelper(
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
    filtersApplied = QtCore.pyqtSignal(bool)
    filteredVisibility = QtCore.pyqtSignal(bool)

    def __init__(
        self,
        filter_manager=None,
        filter_helper=None,
        tree_manager=None,
        parent=None,
    ):
        super().__init__(parent)
        self.filter_helper = filter_helper
        self.dialogs = Dialogs()
        self.icons = Icons()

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

        if self.filter_helper is None and tree_manager is not None:
            self.filter_helper = TreeFilterHelper(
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
        self.is_filter_applied =False

        # -------------------------------------------------
        # UI initialization
        # -------------------------------------------------

        self._build_ui()
        self._connect_signals()

        self.expression_editor.set_expression(
            self.filters.get_expression()
        )
        self.show_filters=self.expression_editor.show_available_filters
        self._show_available_filters(self.show_filters)
        self.show_exporter=self.expression_editor.show_exporter
        self._show_exporter(self.show_exporter)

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

        self.expression_editor.clearHistory.connect(
            self._clear_expression_history
        )

        self.expression_editor.showExporter.connect(
            self._show_exporter
        )

        self.expression_editor.showAvailableFilters.connect(
            self._show_available_filters
        )

        self.expression_editor.filteredVisibility.connect(
            self.filteredVisibility.emit
        )

        # ----------------------------------------------------
        # History
        # ----------------------------------------------------

        self.load_history_button.clicked.connect(
            self._import_history
        )

        self.save_history_button.clicked.connect(
            self._export_history
        )

        self.history_combo.activated.connect(
            lambda index: self._history_selected()
        )

        # ----------------------------------------------------
        # Apply / Clear
        # ----------------------------------------------------

        self.apply_button.clicked.connect(
            self._on_apply_toggled
        )

        # self.clear_button.clicked.connect(
        #     self._clear_filters
        # )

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

    def _create_predicate(self, filter_data):

        if self.filter_helper is None:
            raise RuntimeError(
                "TreeFilterHelper is required to create predicates."
            )

        return self.filter_helper.get_predicate(filter_data)
    
    def _create_subtree_predicate(self, filter_data):

        if self.filter_helper is None:
            raise RuntimeError(
                "TreeFilterHelper is required to create predicates."
            )

        return self.filter_helper.get_subtree_predicate(filter_data)
    
    def set_database_fields(self,database_fields:list[str]):
        self.filter_helper.set_database_fields(database_fields)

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
        dialog = FilterEditorDialog(parent=self)

        if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return

        filter_data = dialog.get_definition()

        try:
            # Assign runtime predicate.
            filter_data.predicate = self._create_predicate(
                filter_data
            )
            # Assign runtime subtree predicate.
            filter_data.subtree_predicate = self._create_subtree_predicate(
                filter_data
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

        dialog = FilterEditorDialog(
            definition=node_filter,
            parent=self,
        )

        if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return

        updated = dialog.get_definition()

        try:

            # Validate ID.
            if updated.id != old_id:

                if self.filters.has_filter(updated.id):
                    raise ValueError(
                        f"Filter ID already exists: {updated.id}"
                    )

            # Create the new predicate before modifying
            # the existing filter.
            predicate = self.filter_helper.get_predicate(updated)

            # Update existing FilterData.
            node_filter.id = updated.id
            node_filter.name = updated.name

            node_filter.filter_type = updated.filter_type
            node_filter.field = updated.field
            node_filter.operator = updated.operator

            node_filter.set_value(updated.value)

            node_filter.enabled = updated.enabled
            node_filter.description = updated.description

            node_filter.predicate = predicate

            # Update manager dictionary and expression references.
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
    
    def _import_history(self):
        filename = self.dialogs.openFileNameDialog(6,"Import Filter and History")
        if not filename:
            return

        try:
            with open(filename, "r", encoding="utf-8") as file:
                data = json.load(file)

            if not isinstance(data, dict):
                raise ValueError("Invalid configuration file.")

            if data.get("version") != 1:
                raise ValueError("Unsupported configuration version.")

            # ------------------------------------
            # Restore filters
            # ------------------------------------

            filters_data = data.get("filters")

            if not isinstance(filters_data, dict):
                raise ValueError("Missing filter definitions.")

            self.filters.load_dict(filters_data,
                predicate_factory=self._create_predicate,
                subtree_predicate_factory=self._create_subtree_predicate)

            # ------------------------------------
            # Restore history
            # ------------------------------------

            history = data.get("history", [])

            if not isinstance(history, list):
                raise ValueError("Invalid expression history.")

            self._expression_history = list(dict.fromkeys(
                item.strip()
                for item in history
                if isinstance(item, str) and item.strip()
            ))[:self._max_history]

            self._refresh_history_combo()

            # ------------------------------------
            # Restore current expression
            # ------------------------------------

            expression = data.get("expression", "")

            if expression:
                self.expression_editor.text_editor.setPlainText(
                    expression
                )

                self.expression_editor.parse_text_expression()

            else:
                self.expression_editor.clear()

            # ------------------------------------
            # Refresh GUI
            # ------------------------------------

            self._refresh_filter_list()
            self.refresh_filters()
            self.expression_editor.refresh()

        except (OSError, ValueError, TypeError, KeyError) as exc:

            QtWidgets.QMessageBox.critical(
                self,
                "Import Configuration",
                f"Could not import configuration:\n{exc}",
            )
    
    def _export_history(self):
        filename = self.dialogs.saveFileDialog(6,"Export Filter and History")
        if not filename:
            return
        path = FM.extract_path(filename,True) 
        filename = os.path.join(path, FM.extract_filename(filename,False) + ".json")
        try:
            expression = self.expression_editor.get_expression()

            data = {
                "version": 1,

                "filters": self.filters.to_dict(),

                "expression": (
                    self.expression_editor._expression_to_text(expression)
                    if expression is not None
                    else ""
                ),

                "history": self._expression_history,
            }

            with open(filename, "w", encoding="utf-8") as file:
                json.dump(
                    data,
                    file,
                    indent=4,
                    ensure_ascii=False,
                )

        except (OSError, ValueError, TypeError) as exc:

            QtWidgets.QMessageBox.critical(
                self,
                "Export Configuration",
                f"Could not export configuration:\n{exc}",
            )
    
    def _refresh_filter_list(self):
        self.filter_list.clear()
        for node_filter in self.filters.get_filters():
            item = QtWidgets.QListWidgetItem(
                f"{node_filter.name} [{node_filter.id}]"
            )
            item.setData(
                QtCore.Qt.ItemDataRole.UserRole,
                node_filter.id,
            )

            if not node_filter.enabled:
                item.setForeground(
                    QtGui.QColor("gray")
                )

                item.setText(
                    item.text() + " (disabled)"
                )

            self.filter_list.addItem(item)

        self.edit_button.setEnabled(False)
        self.remove_button.setEnabled(False)
        self.enable_button.setEnabled(False)

    def export_filters(self, filename):
        try:
            with open(filename, "w", encoding="utf-8") as file:
                json.dump(
                    self.filters.to_dict(),
                    file,
                    indent=4,
                    ensure_ascii=False,
                )

        except (OSError, TypeError, ValueError) as exc:
            QtWidgets.QMessageBox.critical(
                self,
                "Export Filters",
                str(exc),
            )
            return False

        return True


    def import_filters(self, filename):

        try:
            with open(filename, "r", encoding="utf-8") as file:
                data = json.load(file)

            self.filters.load_dict(data)

            self._refresh_filter_list()
            self.expression_editor.refresh()

            return True

        except (OSError, TypeError, ValueError) as exc:
            QtWidgets.QMessageBox.critical(
                self,
                "Import Filters",
                str(exc),
            )
            return False

    def _history_selected(self):
        expression = self.history_combo.currentText().strip()
        if not expression:
            return

        self.expression_editor.text_editor.setPlainText(expression)
        self.expression_editor.parse_text_expression()
    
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

    def _show_exporter(self,enable:bool):
        self.show_exporter = enable #self.expression_editor.show_exporter
        self.filter_exporter_group.setVisible(self.show_exporter)
        
    def _show_available_filters(self,enable:bool):
        self.show_filters=enable #self.expression_editor.show_available_filters
        self.filter_group.setVisible(self.show_filters)
    
    def _clear_expression_history(self):
        self._expression_history.clear()
        self._current_expression = None
        self.history_combo.clear()
    
    def _on_apply_toggled(self, checked):
        if checked:
            self.expression_editor.parse_text_expression()
            self._apply_filters()

            # Validation failed: revert toggle
            if not self.is_filter_applied:
                self.apply_button.blockSignals(True)
                self.apply_button.setChecked(False)
                self.apply_button.blockSignals(False)

        else:
            self._clear_filters()

        if self.is_filter_applied:
            self.apply_button.setIcon(self.icons.icon("filtersolid","darkgreen"))
            self.apply_button.setText("ON")
            self.apply_button.setStyleSheet("""
                QPushButton {
                    background-color: #269B50;
                    color: white;
                    font-weight: bold;
                    border-radius: 3px;
                    padding: 3px 8px;
                }
            """)

        else:
            self.apply_button.setIcon(
            self.icons.icon("filtersolid","blue"))
            self.apply_button.setText("OFF")
            self.apply_button.setStyleSheet("")
        self.filtersApplied.emit(self.is_filter_applied)
        self.set_visibility()

    def set_visibility(self):
        visibility= self.expression_editor.visibility_checkbox.isChecked()
        if visibility:
            self.filteredVisibility.emit(visibility and self.is_filter_applied)
        else:
            self.filteredVisibility.emit(False)
    
    def clear_visibility(self):
        self.filteredVisibility.emit(False)
    
    def external_toggle_apply_filters(self):
        checked = self.is_filter_applied #self.apply_button.isChecked()
        self._on_apply_toggled(not checked)

    def _apply_filters(self):
        self.is_filter_applied=False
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
        self.is_filter_applied=True
        self.applyRequested.emit()
    

    def _add_expression_history(self, expression):
        if expression is None:
            return
        expression_text = (
            self.expression_editor._expression_to_text(expression)
        )
        if not expression_text:
            return
        if expression_text in self._expression_history:
            self._expression_history.remove(expression_text)

        self._expression_history.insert(0, expression_text)
        self._expression_history = (
            self._expression_history[:self._max_history]
        )

        self._refresh_history_combo()
    
    def _refresh_history_combo(self):
        self.history_combo.blockSignals(True)
        self.history_combo.clear()
        self.history_combo.addItems(
            self._expression_history
        )
        self.history_combo.blockSignals(False)

    def _clear_filters(self):
        self.expression_editor.clear()

        self.filters.clear_expression()

        self._expression = ""
        self._expression_tree = None
        self._expression_valid = False
        self._expression_error = ""

        # self.expression_status.setText(
        #     "○ No expression defined. All nodes are visible."
        # )
        self.expressionChanged.emit(None)
        self.is_filter_applied=False
        self.filtersChanged.emit()
        self.applyRequested.emit()

    # ============================================================
    # VALIDATE EXPRESSION
    # ============================================================

    def validate_expression(self):
        expression = self.expression_editor.get_expression()
        if expression is None:
            # self.expression_status.setText(
            #     "No expression defined. All nodes are visible."
            # )
            self.apply_button.setChecked(True)

            return True

        try:
            self.filters._validate_expression(expression)

            # self.expression_status.setText(
            #     "✓ Expression is valid."
            # )
            self.apply_button.setChecked(True)

            return True

        except (ValueError, TypeError) as exc:
            # self.expression_status.setText(
            #     f"⚠ Invalid expression: {exc}"
            # )
            self.apply_button.setChecked(False)
            return False

    # ========================================================
    # UI CONSTRUCTION
    # ========================================================


    def _build_ui(self):

        main_layout = QtWidgets.QVBoxLayout(self)

        main_layout.setContentsMargins(3, 3, 3, 3)
        main_layout.setSpacing(3)

        # ====================================================
        # FILTER SECTION (HIDDEN/COLLAPSIBLE)
        # ====================================================

        self.filter_group = QtWidgets.QGroupBox("Available Filters")

        filter_layout = QtWidgets.QVBoxLayout(self.filter_group)

        self.filter_list = QtWidgets.QListWidget()
        self.filter_list.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.SingleSelection
        )
        self.filter_list.setAlternatingRowColors(True)

        filter_layout.addWidget(self.filter_list)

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

        main_layout.addWidget(self.filter_group)

        # ====================================================
        # EXPRESSION + APPLY BUTTON
        # ====================================================

        expression_row = QtWidgets.QHBoxLayout()
        expression_row.setContentsMargins(0, 0, 0, 0)
        expression_row.setSpacing(3)

        # ----------------------------------------------------
        # Expression frame
        # ----------------------------------------------------

        self.expression_frame = QtWidgets.QFrame()

        self.expression_frame.setFrameShape(
            QtWidgets.QFrame.Shape.NoFrame
        )

        self.expression_frame.setContentsMargins(0, 0, 0, 0)

        self.expression_frame.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Preferred
        )

        expression_layout = QtWidgets.QVBoxLayout(
            self.expression_frame
        )

        expression_layout.setContentsMargins(0, 0, 0, 0)
        expression_layout.setSpacing(0)

        self.expression_editor = FilterExpressionEditor(
            filter_manager=self.filters,
            parent=self.expression_frame
        )

        expression_layout.addWidget(self.expression_editor)

        expression_row.addWidget(self.expression_frame, 1)

        # ----------------------------------------------------
        # Apply button - vertical column
        # ----------------------------------------------------

        self.apply_button = QtWidgets.QPushButton("OFF")
        self.apply_button.setCheckable(True)
        self.apply_button.setFixedWidth(55)

        self.apply_button.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Fixed,
            QtWidgets.QSizePolicy.Policy.Expanding
        )
        self.apply_button.setIcon(
            self.icons.icon("filtersolid","blue")
            )

        self.apply_button.setToolTip("Enable / Disable filters")

        expression_row.addWidget(self.apply_button)

        main_layout.addLayout(expression_row)

        # ====================================================
        # EXPORT SECTION (HIDDEN/COLLAPSIBLE)
        # ====================================================

        self.filter_exporter_group = QtWidgets.QGroupBox(
            "Filter Exporter"
        )
        self.filter_exporter_group.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Ignored,
            QtWidgets.QSizePolicy.Policy.Fixed
        )

        history_exporter_layout = QtWidgets.QHBoxLayout(
            self.filter_exporter_group
        )
        history_exporter_layout.addWidget(
            QtWidgets.QLabel("Expression history:")
        )
        history_exporter_layout.setContentsMargins(5, 5, 5, 5)
        history_exporter_layout.setSpacing(3)

        self.history_combo = QtWidgets.QComboBox()
        self.history_combo.setMinimumWidth(0)
        self.history_combo.setMaximumWidth(180)

        self.history_combo.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Ignored,
            QtWidgets.QSizePolicy.Policy.Fixed
        )
        self.history_combo.setSizeAdjustPolicy(
            QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.history_combo.setMinimumContentsLength(12)

        history_exporter_layout.addWidget(
            self.history_combo, 1
        )

        self.load_history_button = QtWidgets.QPushButton("Load")
        self.load_history_button.setIcon(self.icons.icon("open file"))
        self.save_history_button = QtWidgets.QPushButton("Save")
        self.save_history_button.setIcon(self.icons.icon("save file"))

        history_exporter_layout.addWidget(
            self.load_history_button
        )

        history_exporter_layout.addWidget(
            self.save_history_button
        )

        main_layout.addWidget(self.filter_exporter_group)

        

        # ====================================================
        # INITIAL STATE
        # ====================================================

        self.edit_button.setEnabled(False)
        self.remove_button.setEnabled(False)
        self.enable_button.setEnabled(False)
        self.apply_button.setEnabled(True)
        self.apply_button.setCheckable(True)
        self.apply_button.setChecked(False)

    
    # ========================================================
    # EXPRESSION VALIDATION
    # ========================================================

    def validate_expression(self):
        expression = self.expression_editor.get_expression()
        self._expression = expression
        if expression is None:
            self._expression_tree = None
            self._expression_valid = True
            self._expression_error = ""
            self.validationChanged.emit(True, "")
            return True

        try:

            self.filters._validate_expression(expression)

            self._expression_tree = expression
            self._expression_valid = True
            self._expression_error = ""
            self.validationChanged.emit(True, "")

            return True

        except (ValueError, TypeError) as exc:

            self._expression_tree = None
            self._expression_valid = False
            self._expression_error = str(exc)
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


