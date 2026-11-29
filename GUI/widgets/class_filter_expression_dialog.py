# class_filter_expression_dialog.py
import re

from PyQt6 import QtCore, QtWidgets

from controllers.class_node_filter_manager import (
    FilterNode,
    AndNode,
    OrNode,
)


class FilterExpressionDialog(QtWidgets.QDialog):
    """
    Visual editor for constructing NodeFilterManager expressions.

    Supports:

        Filter A && Filter B

        Filter A || Filter B

        Filter A && (Filter B || Filter C)

    Returns a FilterExpression tree.

    Disabled filters are retained in the expression and
    reported to the user as warnings.
    """

    def __init__(
        self,
        filter_manager,
        parent=None,
        expression=None,
    ):
        super().__init__(parent)

        self.filters = filter_manager
        self.expression = expression

        self.result_expression = None

        self.setWindowTitle("Filter Expression Editor")
        self.resize(650, 520)

        self._build_ui()
        self._connect_signals()

        self._load_expression()

    # ---------------------------------------------------------
    # UI
    # ---------------------------------------------------------

    def _build_ui(self):

        main_layout = QtWidgets.QVBoxLayout(self)

        # -----------------------------------------------------
        # Available filters
        # -----------------------------------------------------

        filters_group = QtWidgets.QGroupBox(
            "Available Filters"
        )

        filters_layout = QtWidgets.QVBoxLayout(
            filters_group
        )

        self.filter_list = QtWidgets.QListWidget()

        self.filter_list.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.SingleSelection
        )

        filters_layout.addWidget(self.filter_list)

        self.add_filter_button = QtWidgets.QPushButton(
            "Add Filter →"
        )

        filters_layout.addWidget(self.add_filter_button)

        main_layout.addWidget(filters_group)

        # -----------------------------------------------------
        # Expression
        # -----------------------------------------------------

        expression_group = QtWidgets.QGroupBox(
            "Logical Expression"
        )

        expression_layout = QtWidgets.QVBoxLayout(
            expression_group
        )

        self.expression_edit = QtWidgets.QLineEdit()

        self.expression_edit.setPlaceholderText(
            "Example: f1 && (f2 || f3)"
        )

        self.build_button = QtWidgets.QPushButton("Build")
        expression_input = QtWidgets.QHBoxLayout()
        expression_input.addWidget(self.expression_edit,1)

        expression_input.addWidget(self.build_button)

        expression_layout.addLayout(expression_input)

        self.expression_tree = QtWidgets.QTreeWidget()

        self.expression_tree.setHeaderHidden(True)
        self.expression_tree.setRootIsDecorated(True)
        self.expression_tree.setItemsExpandable(True)
        self.expression_tree.setExpandsOnDoubleClick(False)

        self.expression_tree.setEditTriggers(
            QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.expression_tree.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.NoSelection
        )

        self.expression_tree.setHeaderLabels(
            ["Expression", "Status"]
        )

        self.expression_tree.setColumnWidth(0, 400)

        expression_layout.addWidget(
            self.expression_tree
        )

        # -----------------------------------------------------
        # Expression controls
        # -----------------------------------------------------

        controls = QtWidgets.QHBoxLayout()

        self.show_tree_checkbox = QtWidgets.QCheckBox(
            "Show expression tree"
        )

        self.show_tree_checkbox.setChecked(True)

        self.show_tree_checkbox.toggled.connect(
            self.expression_tree.setVisible
        )

        expression_layout.addLayout(controls)

        main_layout.addWidget(expression_group, 1)

        # -----------------------------------------------------
        # Warning / validation
        # -----------------------------------------------------

        self.message_label = QtWidgets.QLabel()

        self.message_label.setWordWrap(True)

        main_layout.addWidget(self.message_label)

        # -----------------------------------------------------
        # Dialog buttons
        # -----------------------------------------------------

        buttons = QtWidgets.QHBoxLayout()

        self.clear_button = QtWidgets.QPushButton(
            "Clear Expression"
        )

        self.cancel_button = QtWidgets.QPushButton(
            "Cancel"
        )

        self.ok_button = QtWidgets.QPushButton(
            "OK"
        )

        self.ok_button.setDefault(True)

        buttons.addWidget(self.clear_button)
        buttons.addStretch()
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.ok_button)

        main_layout.addLayout(buttons)

    # ---------------------------------------------------------
    # Signals
    # ---------------------------------------------------------

    def _connect_signals(self):

        self.build_button.clicked.connect(
            self._build_expression_from_input
        )

        self.expression_edit.returnPressed.connect(
            self._build_expression_from_input
        )

        self.add_filter_button.clicked.connect(
            self._add_selected_filter
        )

        self.clear_button.clicked.connect(
            self._clear_expression
        )

        self.cancel_button.clicked.connect(
            self.reject
        )

        self.ok_button.clicked.connect(
            self._accept_expression
        )

    # ---------------------------------------------------------
    # Available filters
    # ---------------------------------------------------------

    def _refresh_filter_list(self):

        self.filter_list.clear()

        for node_filter in self.filters.get_filters():

            item = QtWidgets.QListWidgetItem(
                f"{node_filter.name}  [{node_filter.id}]"
            )

            item.setData(
                QtCore.Qt.ItemDataRole.UserRole,
                node_filter.id,
            )

            if not node_filter.enabled:
                item.setText(
                    item.text() + "  (disabled)"
                )

                item.setForeground(
                    QtCore.Qt.GlobalColor.gray
                )

            self.filter_list.addItem(item)

    # ---------------------------------------------------------
    # Expression loading
    # ---------------------------------------------------------

    def _load_expression(self):
        if self.expression is not None:
            self.expression_edit.setText(
                self._expression_to_text(self.expression)
        )

        self._refresh_filter_list()

        self.expression_tree.clear()

        if self.expression is None:
            return

        root = self._expression_to_item(
            self.expression
        )

        if root:
            self.expression_tree.addTopLevelItem(root)
            root.setExpanded(True)

        self._update_message()

    def _expression_to_item(self, expression):

        if isinstance(expression, FilterNode):

            node_filter = self.filters.get_filter(
                expression.filter_id
            )

            if node_filter is None:
                name = expression.filter_id
                status = "Missing"
            else:
                name = node_filter.name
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
                    QtCore.Qt.GlobalColor.gray,
                )

            return item

        if isinstance(expression, AndNode):
            label = "AND  ( && )"

        elif isinstance(expression, OrNode):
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
            ("AND" if isinstance(expression, AndNode) else "OR", None),
        )

        for child in expression.children:
            child_item = self._expression_to_item(child)

            if child_item:
                item.addChild(child_item)

        return item

    # ---------------------------------------------------------
    # Message
    # ---------------------------------------------------------

    def _update_message(self):

        warnings = []

        def inspect(item):

            data = item.data(
                0,
                QtCore.Qt.ItemDataRole.UserRole,
            )

            if not data:
                return

            kind, filter_id = data

            if kind == "FILTER":

                node_filter = self.filters.get_filter(
                    filter_id
                )

                if node_filter is None:
                    warnings.append(
                        f"Filter {filter_id!r} no longer exists."
                    )

                elif not node_filter.enabled:
                    warnings.append(
                        f"Filter {filter_id!r} is disabled."
                    )

            for index in range(item.childCount()):
                inspect(item.child(index))

        for index in range(
            self.expression_tree.topLevelItemCount()
        ):
            inspect(
                self.expression_tree.topLevelItem(index)
            )

        if warnings:
            self.message_label.setText(
                "⚠ " + "\n".join(warnings)
            )
        else:
            self.message_label.setText("")

    # ---------------------------------------------------------
    # Add filter
    # ---------------------------------------------------------

    def _add_selected_filter(self):

        selected = self.filter_list.currentItem()

        if selected is None:
            return

        filter_id = selected.data(
            QtCore.Qt.ItemDataRole.UserRole
        )

        node_filter = self.filters.get_filter(filter_id)

        if node_filter is None:
            return

        item = QtWidgets.QTreeWidgetItem(
            [
                node_filter.name,
                "Enabled" if node_filter.enabled else "Disabled"
            ]
        )

        item.setData(
            0,
            QtCore.Qt.ItemDataRole.UserRole,
            ("FILTER", filter_id),
        )

        self._insert_item(item)

        self._update_message()

    # ---------------------------------------------------------
    # Add operator
    # ---------------------------------------------------------

    def _add_operator(self, operator):

        label = "AND  ( && )" if operator == "AND" else "OR  ( || )"

        item = QtWidgets.QTreeWidgetItem(
            [label, "Group"]
        )

        item.setData(
            0,
            QtCore.Qt.ItemDataRole.UserRole,
            (operator, None),
        )

        self._insert_item(item)

        self._update_message()

    # ---------------------------------------------------------
    # Add group
    # ---------------------------------------------------------

    def _add_group(self):

        item = QtWidgets.QTreeWidgetItem(
            ["AND  ( && )", "Group"]
        )

        item.setData(
            0,
            QtCore.Qt.ItemDataRole.UserRole,
            ("AND", None),
        )

        self._insert_item(item)

        self._update_message()

    # ---------------------------------------------------------
    # Insert item
    # ---------------------------------------------------------

    def _insert_item(self, item):

        selected = self.expression_tree.currentItem()

        if selected is None:
            self.expression_tree.addTopLevelItem(item)

        elif selected.parent() is not None:
            selected.parent().insertChild(
                selected.parent().indexOfChild(selected) + 1,
                item,
            )

        else:
            self.expression_tree.insertTopLevelItem(
                self.expression_tree.indexOfTopLevelItem(selected) + 1,
                item,
            )

        self.expression_tree.setCurrentItem(item)

        item.setExpanded(True)

    # ---------------------------------------------------------
    # Remove
    # ---------------------------------------------------------

    def _remove_selected(self):

        item = self.expression_tree.currentItem()

        if item is None:
            return

        parent = item.parent()

        if parent:
            parent.removeChild(item)
        else:
            index = self.expression_tree.indexOfTopLevelItem(item)

            self.expression_tree.takeTopLevelItem(index)

        self._update_message()

    # ---------------------------------------------------------
    # Move
    # ---------------------------------------------------------

    def _move_selected(self, direction):

        item = self.expression_tree.currentItem()

        if item is None:
            return

        parent = item.parent()

        if parent is None:
            container = self.expression_tree
            index = container.indexOfTopLevelItem(item)
            count = container.topLevelItemCount()
        else:
            container = parent
            index = parent.indexOfChild(item)
            count = parent.childCount()

        new_index = index + direction

        if new_index < 0 or new_index >= count:
            return

        if parent is None:
            container.takeTopLevelItem(index)
            container.insertTopLevelItem(new_index, item)
        else:
            container.takeChild(index)
            container.insertChild(new_index, item)

        self.expression_tree.setCurrentItem(item)

    # ---------------------------------------------------------
    # Clear
    # ---------------------------------------------------------

    def _clear_expression(self):

        self.expression_tree.clear()
        self.message_label.clear()

    # ---------------------------------------------------------
    # Convert UI item to expression tree
    # ---------------------------------------------------------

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
                raise ValueError(
                    f"Unknown filter: {filter_id!r}"
                )

            return FilterNode(filter_id)

        children = [
            self._item_to_expression(
                item.child(index)
            )
            for index in range(item.childCount())
        ]

        if not children:
            raise ValueError(
                "An expression group cannot be empty."
            )

        if kind == "AND":
            return AndNode(children)

        if kind == "OR":
            return OrNode(children)

        raise ValueError(
            f"Unknown expression operation: {kind}"
        )

    # ---------------------------------------------------------
    # Build expression
    # ---------------------------------------------------------

    def _build_expression(self):

        count = self.expression_tree.topLevelItemCount()

        if count == 0:
            return None

        if count == 1:
            return self._item_to_expression(
                self.expression_tree.topLevelItem(0)
            )

        return AndNode([
            self._item_to_expression(
                self.expression_tree.topLevelItem(index)
            )
            for index in range(count)
        ])

    # ---------------------------------------------------------
    # Accept
    # ---------------------------------------------------------

    def _accept_expression(self):

        try:
            expression = self._build_expression()

            self.filters._validate_expression(expression)

        except (ValueError, TypeError) as exc:

            QtWidgets.QMessageBox.warning(
                self,
                "Invalid Expression",
                str(exc),
            )

            return

        self.result_expression = expression

        self.accept()

    # ---------------------------------------------------------
    # Public API
    # ---------------------------------------------------------

    def get_expression(self):

        if self.result() != QtWidgets.QDialog.DialogCode.Accepted:
            return None

        return self.result_expression
    

    def _parse_expression(self, text):
        """
        Parse a filter expression into FilterNode, AndNode and OrNode.

        Precedence:
            && before ||
            parentheses override precedence.
        """

        token_pattern = re.compile(
            r"\s*(\&\&|\|\||\(|\)|[A-Za-z_][A-Za-z0-9_]*)"
        )

        tokens = []
        position = 0

        while position < len(text):

            match = token_pattern.match(text, position)

            if not match:
                raise ValueError(
                    f"Invalid character at position {position}: "
                    f"{text[position]!r}"
                )

            tokens.append(match.group(1))
            position = match.end()

        if not tokens:
            raise ValueError("Expression is empty.")

        index = 0

        def current():
            return tokens[index] if index < len(tokens) else None

        def consume(expected=None):

            nonlocal index

            token = current()

            if token is None:
                raise ValueError("Unexpected end of expression.")

            if expected is not None and token != expected:
                raise ValueError(
                    f"Expected {expected!r}, got {token!r}"
                )

            index += 1
            return token

        def parse_primary():

            token = current()

            if token == "(":

                consume("(")

                node = parse_or()

                if current() != ")":
                    raise ValueError("Missing closing parenthesis.")

                consume(")")

                return node

            if token in (None, "&&", "||", ")"):
                raise ValueError(
                    f"Unexpected token: {token!r}"
                )

            filter_id = consume()

            if not self.filters.has_filter(filter_id):
                raise ValueError(
                    f"Unknown filter: {filter_id!r}"
                )

            return FilterNode(filter_id)

        def parse_and():

            children = [parse_primary()]

            while current() == "&&":

                consume("&&")
                children.append(parse_primary())

            if len(children) == 1:
                return children[0]

            return AndNode(children)

        def parse_or():

            children = [parse_and()]

            while current() == "||":

                consume("||")
                children.append(parse_and())

            if len(children) == 1:
                return children[0]

            return OrNode(children)

        result = parse_or()

        if index != len(tokens):
            raise ValueError(
                f"Unexpected token: {current()!r}"
            )

        return result
    

    def _build_expression_from_input(self):

        text = self.expression_edit.text().strip()

        try:

            expression = self._parse_expression(text)

            self.expression_tree.clear()

            root = self._expression_to_item(expression)

            if root:
                self.expression_tree.addTopLevelItem(root)
                root.setExpanded(True)

            self.result_expression = expression

            self._update_message()

            return True

        except (ValueError, TypeError) as exc:

            self.message_label.setText(
                f"⚠ {exc}"
            )

            self.expression_tree.clear()

            return False
        
    
    def _expression_to_text(self, expression):

        if isinstance(expression, FilterNode):
            return expression.filter_id

        if isinstance(expression, AndNode):
            return " && ".join(
                self._expression_to_text(child)
                if isinstance(child, FilterNode)
                else f"({self._expression_to_text(child)})"
                for child in expression.children
            )

        if isinstance(expression, OrNode):
            return " || ".join(
                self._expression_to_text(child)
                if isinstance(child, FilterNode)
                else f"({self._expression_to_text(child)})"
                for child in expression.children
            )

        raise TypeError(
            f"Unknown expression: {type(expression).__name__}"
        )



