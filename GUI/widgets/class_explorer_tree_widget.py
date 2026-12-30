# class_explorer_tree_widget.py
import os
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QTreeView,
    QLineEdit,
    QLabel,
    QMenu,
    QListWidget,
)
from PyQt6.QtCore import (QSortFilterProxyModel, 
                          QModelIndex, 
                          QEvent ,
                          QSize)
from PyQt6.QtWidgets import (QAbstractItemView, 
                             QListWidgetItem,
                             QHeaderView , 
                             QSizePolicy)

from PyQt6.QtCore import Qt, pyqtSignal
from models.class_explorer_config import ExplorerConfig
from models.class_enums_definitions import (SelectionByTypeMode, 
                                            SelectionMode, 
                                            CheckBoxMode, 
                                            VisibilityMode)
from models.class_explorer_tree_model import ExplorerTreeModel, TreeNode, TreeColumn
from models.class_action_provider import DefaultFileActionProvider
from models.class_style_provider import DefaultFileOptionStyle
from models.class_provider_engine import DefaultProviderEngine
from models.class_lazy_loader import LazyLoaderProvider
from PyQt6.QtGui import QShortcut, QKeySequence
from widgets.class_optionpopup_widget import OptionPopup, OptionDelegate
from widgets.class_export_widget import ExportWidget

from controllers.class_tree_node_manager import (TreeManager)


class ExplorerTreeWidget(QWidget):

    nodeClicked = pyqtSignal(TreeNode)
    nodeDoubleClicked = pyqtSignal(TreeNode)
    nodeRightClicked = pyqtSignal(TreeNode)
    userSelectionChanged = pyqtSignal(list)
    currentSelectionChanged = pyqtSignal(list)
    actionEvaluated = pyqtSignal(object,object)
    nodeExpanded = pyqtSignal(TreeNode)
    nodeCollapsed = pyqtSignal(TreeNode)
    lazyLoading = pyqtSignal(bool)
    exportRequested = pyqtSignal(dict)
    exportFieldsChanged = pyqtSignal(list)
    exportSelectionChanged = pyqtSignal(tuple)
    exportFormatChanged = pyqtSignal(tuple)
    filtersApplied = pyqtSignal(bool)

    def __init__(self, config: ExplorerConfig, parent=None):
        super().__init__(parent)

        self.config = config
        self.provider = config.provider or DefaultProviderEngine()
        self.action_provider = config.action_provider
        self.filter_provider = config.filter_provider
        self.optionspopup_provider = config.optionspopup_provider or DefaultFileOptionStyle()
        self._current_nodes = []
        self.user_typing=False
        self.expanding_many = False
        self.hide_files_state = False
        self.hide_filtered_state = False
        self.current_matches = []
        self.current_completion = ""
        self._tab_pressed = False
        self._build_manager()
        self._build_model()
        self._build_ui()
        self._connect()
        self._setup_shortcuts()
        # Expand / Collapse nodes
        self._walk_tree_expansion(self.t_m.root)
    
    def _build_manager(self):
        if self.config.root_node is None:
            raise ValueError("ExplorerConfig.root_node required")
        self.t_m = TreeManager(self.config.root_node)
    
    def _build_model(self):
        self.model = ExplorerTreeModel(self.config)
        self.model.t_m = self.t_m
        self.model.set_new_explorer_style(self.config.explorer_style)
        self.model.set_new_tree_style(self.config.tree_style)
        self.model.userSelectionChanged.connect(self.userSelectionChanged.emit)
        self.model.lazyLoading.connect(self.lazyLoading.emit)
        if self.config.lazy_loading:
            lazy = self.config.lazy_loader
            if isinstance(self.config.lazy_loader,LazyLoaderProvider):
                lazy.set_selectionbytypemode(self.config.selection_by_type_mode)
                lazy.set_selectionmode(self.config.selection_mode)
                lazy.set_checkboxmode(self.config.checkbox_mode)
                lazy.set_tree_manager(self.t_m)
                setattr(self.model,"lazy_loader",lazy.lazy_loader)
            else:
                setattr(self.model,"lazy_loader",self.config.lazy_loader)
    
    
    def _build_ui(self):

        self.main_layout = QVBoxLayout(self)

        self.main_layout.setContentsMargins(2, 2, 2, 2)
        self.main_layout.setSpacing(2)

        # -------------------------------------------------
        # Path edit
        # -------------------------------------------------

        if self.config.show_path_edit:
            self.path_edit = QLineEdit()
            self.main_layout.addWidget(self.path_edit)
            self.path_edit.installEventFilter(self)
        else:
            self.path_edit = None

        # -------------------------------------------------
        # Text label
        # -------------------------------------------------

        if self.config.show_label:
            self.text_label = QLabel()
            self.main_layout.addWidget(self.text_label)
            self.set_title_label_text()
        else:
            self.text_label = None

        # -------------------------------------------------
        # Tree
        # -------------------------------------------------

        self.tree = QTreeView()
        self.tree.setModel(self.model)

        has_extra_columns = bool(
            getattr(self.config, "extra_columns", [])
        )

        self.tree.setHeaderHidden(not has_extra_columns)
        self.tree.setAnimated(True)
        self.tree.setUniformRowHeights(True)

        if has_extra_columns:
            self.tree.setRootIsDecorated(True)
            self.tree.setItemsExpandable(True)

            header = self.tree.header()
            header.setStretchLastSection(False)

            for column_index in range(self.model.columnCount()):
                header.setSectionResizeMode(
                    column_index,
                    QHeaderView.ResizeMode.ResizeToContents,
                )

        self.tree.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )

        if self.config.selection_mode == SelectionMode.SINGLE:
            self.tree.setSelectionMode(
                QAbstractItemView.SelectionMode.SingleSelection
            )
        else:
            self.tree.setSelectionMode(
                QAbstractItemView.SelectionMode.ExtendedSelection
            )

        # Tree should consume all remaining space
        self.tree.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        self.tree.setMinimumHeight(0)

        # -------------------------------------------------
        # Filter widget
        # -------------------------------------------------

        self.setup_filter_widget() # self.filter_widget

        self.filter_widget.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed
        )

        self.main_layout.addWidget(self.filter_widget, 0)

        self.filter_widget.filtersApplied.connect(
            self.filtersApplied.emit
        )
        # -------------------------------------------------
        # Explorer tree
        # -------------------------------------------------

        self.main_layout.addWidget(self.tree, 1)

        # -------------------------------------------------
        # Option popup
        # -------------------------------------------------

        self.option_popup = OptionPopup(self)
        self.option_popup.setSpacing(0)

        self.option_popup.setStyleSheet("""
            QListWidget {
                padding: 0px;
                margin: 0px;
            }
            QListWidget::item {
                padding: 2px 4px;
                min-height: 20px;
            }
        """)

        self.option_popup.setIconSize(QSize(16, 16))
        self.option_popup.hide()

        self.option_delegate = OptionDelegate(
            self.optionspopup_provider,
            self.option_popup
        )

        self.option_popup.setItemDelegate(self.option_delegate)
        # -------------------------------------------------
        # Export widget
        # -------------------------------------------------

        self.export_widget = ExportWidget()

        self.export_widget.exportRequested.connect(
            self.exportRequested.emit
        )
        self.export_widget.exportFieldsChanged.connect(
            self.exportFieldsChanged.emit
        )
        self.export_widget.exportFormatChanged.connect(
            self.exportFormatChanged.emit
        )
        self.export_widget.exportSelectionChanged.connect(
            self.exportSelectionChanged.emit
        )

        self.export_widget.hide()

        self.main_layout.addWidget(self.export_widget, 0)

    
    def _connect(self):
        self.tree.clicked.connect(self._on_tree_clicked)
        self.tree.doubleClicked.connect(self._on_tree_double_clicked)
        
        self.tree.expanded.connect(self._on_tree_expanded)
        self.tree.collapsed.connect(self._on_tree_collapsed)

        if (self.path_edit and self.provider):
            # self.path_edit.textChanged.connect(self._path_changed)
            # self.path_edit.textEdited.connect(self._update_tv_from_path)
            self.path_edit.textEdited.connect(self._path_changed)

            self.option_popup.itemClicked.connect(self._option_selected)
            self.option_popup.optionSelected.connect(self._option_text_selected)
            
        if self.action_provider:
            self.action_provider.set_parent_widget(self)
            self.tree.customContextMenuRequested.connect(self._show_context_menu)

        if self.tree.selectionModel():
            self.tree.selectionModel().selectionChanged.connect(self._selection_changed)
    
    def set_title_label_text(self, new_text:str=None):
        if not self.text_label:
            return
        if not new_text:
            self.text_label.setText(self.config.root_node.name)
        else:
            self.text_label.setText(str(new_text))
    
    def show_filter_widget(self,show_fw=True):
        if self.filter_widget is None:
            return
        if show_fw:
            self.filter_widget.show()
        else:
            self.filter_widget.hide()

    def show_export_widget(self,show_ew=True):
        if show_ew:
            self.export_widget.show()
        else:
            self.export_widget.hide()

    def _fetch(self, index):
        if self.model.canFetchMore(index):
            self.model.fetchMore(index)
        else:
            self.model.trigger_filtering(index)
    
    def _update_current_matches(self):
        if hasattr(self.provider, "get_possible_path_list"):
            text=self.path_edit.text()
            self.current_matches = self.provider.get_possible_path_list(text)
        else:
            self.current_matches = []
    
    def _path_changed(self, text):

        if not self.provider:
            return

        if not text:
            self.current_matches = []
            self.option_popup.hide()
            return

        if hasattr(self.provider, "get_possible_path_list"):
            self.current_matches = self.provider.get_possible_path_list(text)
        else:
            self.current_matches = []

        if hasattr(self.provider, "get_autocomplete_data"):
            completed, options, matches = self.provider.get_autocomplete_data(text)

            if len(matches) > 1:
                initials = self.provider.get_initial_letters(options)
                tooltip = (
                    f"[{len(matches)} options starting with {initials}]"
                )

                self.path_edit.setToolTip(tooltip)
            else:
                self.path_edit.setToolTip("")
        # Update tree preview (only if path has a valid location)
        if self.current_matches:
            self._update_tv_from_path(text)

        # Suggestions are available, but popup stays hidden
        self.option_popup.hide()

        if hasattr(self.provider, "get_label_text"):
            label_txt = self.provider.get_label_text()

            if self.text_label and label_txt:
                self.text_label.setText(label_txt)


    # --------------------------------------------------
    # Access helpers
    # --------------------------------------------------

    def current_node(self):
        idx = self.tree.currentIndex()
        if not idx.isValid():
            return None
        return self.model.get_node_from_index(idx)
    
    def selected_nodes(self):
        return self.t_m.get_selected_nodes()
    
    def selected_ids(self):
        return self.t_m.get_selected_ids()
    
    def expanded_nodes(self):
        return self.t_m.get_expanded_nodes()
    
    def expanded_ids(self):
        return self.t_m.get_expanded_ids()
    
    def loaded_nodes(self):
        return self.t_m.get_loaded_nodes()
    
    def loaded_ids(self):
        return self.t_m.get_loaded_ids()
    
    def unloaded_nodes(self):
        return self.t_m.get_unloaded_nodes()
    
    def unloaded_ids(self):
        return self.t_m.get_unloaded_ids()
    
    def refresh(self):
        self.model.layoutChanged.emit()

    # --------------------------------------------------
    # lazy load
    # --------------------------------------------------

    def load_node(self, node:TreeNode, max_level=None):
        """Loads the node branch without expanding. 
        Use max level with node.level to stop loading 
        in a relative depth.
        Examples: 
            load_node(node,node.level) -> just this node
            load_node(node,node.level+1) -> this node and children only
            load_node(node) -> all branch
            """
        if not node:
            return
        index= self.model.index_from_node(node)
        self._fetch(index)
        if max_level is None:
            for child in node.children:
                self.load_node(child,max_level)
        elif isinstance(max_level,int) and node.level < max_level:
            for child in node.children:
                self.load_node(child,max_level)

    def _on_tree_expanded(self, index):
        node = self.model.get_node_from_index(index)
        if not node:
            return
        node.expand = True
        for child in node.children:
            self._walk_tree_expansion(child)
        self.nodeExpanded.emit(node)
        self._fetch(index)
    
    def _on_tree_collapsed(self, index):
        node = self.model.get_node_from_index(index)
        if not node:
            return
        node.expand = False
        self.nodeCollapsed.emit(node)
        self.model.trigger_filtering(index)
    
    def _walk_tree_expansion(self, node: TreeNode):
        index = self.model.get_index_from_node(node)
        if not index.isValid():
            return
        # Collapse or expand if explicitly stated
        is_expanded=self.tree.isExpanded(index)
        if node.expand == True and not is_expanded:
            self.tree.expand(index)
        elif node.expand == False and is_expanded:
            self.tree.collapse(index)

        for child in node.children:
            self._walk_tree_expansion(child)


    
    # --------------------------------------------------
    # Current nodes
    # --------------------------------------------------

    def _on_tree_clicked(self, index):
        node = self.model.get_node_from_index(index)
        self.user_typing = False
        if node:
            self.nodeClicked.emit(node)
    
    def _on_tree_double_clicked(self, index):
        node = self.model.get_node_from_index(index)
        self.user_typing = False
        if node:
            self.nodeDoubleClicked.emit(node)
    
    def current_nodes(self)->list[TreeNode]:
        return self._current_nodes
    
    def current_node(self)->TreeNode:
        if self._current_nodes:
            return self._current_nodes[0]
        return None
    
    def _selection_changed(self, selected, deselected):
        self._current_nodes = []
        for idx in self.tree.selectionModel().selectedRows():
            node = self.model.get_node_from_index(idx)
            if node:
                self._current_nodes.append(node)
        self.currentSelectionChanged.emit(self._current_nodes)
        if not self.user_typing or self.tree.hasFocus():
            self._update_text_edit_from_tv()
        #print("New selection ->",self._current_nodes)

    def toggle_current_nodes(self):
        # print("toggle_current_nodes",len(self._current_nodes))
        if self.config.selection_mode == SelectionMode.SINGLE:
            self.toggle_current_item()
        else:
            for node in self._current_nodes:
                # print(node.name)
                self.t_m.toggle_selection(node)
            self.userSelectionChanged.emit([self._current_nodes])
        self.refresh()
    
    def toggle_current_item(self):
        idx = self.tree.currentIndex()
        if not idx.isValid():
            return
        if self.config.checkbox_mode == CheckBoxMode.NO_CHECKBOX:
            return
        node = self.model.get_node_from_index(idx)
        if not node.selectable:
            return
        current = self.model.data(idx, Qt.ItemDataRole.CheckStateRole)
        if current == Qt.CheckState.Checked:
            state = Qt.CheckState.Unchecked
        else:
            state = Qt.CheckState.Checked
        self.userSelectionChanged.emit([node])
        self.model.setData(idx, state, Qt.ItemDataRole.CheckStateRole)
    
    def _update_text_edit_from_tv(self):
        node=self.current_node()
        path=self.provider.get_full_path_of_node(node)
        if self.path_edit:
            self.path_edit.blockSignals(True)
            self.clear_path_options()
            self.path_edit.setText(path)
            self.path_edit.blockSignals(False)

    # --------------------------------------------------
    # Helpers
    # --------------------------------------------------

    def expand_node(self, node: TreeNode):
        index = self.model.index_from_node(node)
        if index.isValid():
            self.tree.expand(index)

    def collapse_node(self, node: TreeNode):
        index = self.model.index_from_node(node)
        if index.isValid():
            self.tree.collapse(index)
    
    def set_lazy_attribute(self,attribute,value):
        """Set lazy loader atrributes to change behavior: 
            defaults (list)
            locked (list)
            hidden (list)
            blank (list)
            tree_manager (TreeManager)

            selectionbytypemode (SelectionByTypeMode)
            selectionmode (SelectionMode)
            checkboxmode (CheckBoxMode)

            lazy_loader(self,node:TreeNode) (Callable)
        """
        lazy = self.config.lazy_loader
        if not isinstance(lazy, LazyLoaderProvider):
            return
        if hasattr(lazy, attribute):
            setattr(lazy,attribute,value)

    # --------------------------------------------------
    # Generic context menu
    # --------------------------------------------------
    def _show_context_menu(self, pos):
        if not self.config.show_context_menu:
            return
        index = self.tree.indexAt(pos)
        if not index.isValid():
            return

        node = self.model.get_node_from_index(index)
        self.nodeRightClicked.emit(node)
        menu = QMenu(self)

        actions = (self.action_provider.get_actions(node,self.t_m))

        for a in actions:
            if not a.text:
                continue
            visible = (a.visible(node) if callable(a.visible) else a.visible)
            if not visible:
                continue
            if a.separator_before:
                menu.addSeparator()
            qt_action = menu.addAction(a.text)
            enabled = (a.enabled(node) if callable(a.enabled) else a.enabled)
            if a.shortcut and enabled:
                qt_action.setShortcut(QKeySequence(a.shortcut))
            if a.icon:
                qt_action.setIcon(a.icon)
            if a.tip:
                qt_action.setToolTip(a.tip)
                qt_action.setStatusTip(a.tip)
            qt_action.setEnabled(enabled)
            qt_action.setCheckable(a.checkable)
            if a.checkable:
                checked = (a.checked(node) if callable(a.checked) else a.checked)
                qt_action.setChecked(checked)
            

            qt_action.triggered.connect(
                lambda checked=False, a=a: self._execute_action(a))


        menu.exec(self.tree.viewport().mapToGlobal(pos))
        self.refresh()
    
    def _execute_action(self, action):
        result = self.action_provider.execute_action(
            self.current_node(),
            action
        )
        self.actionEvaluated.emit(action,result)
        return result

    # --------------------------------------------------
    # Generic shortcuts
    # --------------------------------------------------

    def _setup_shortcuts(self):
        self.shortcuts = []
        if not self.action_provider:
            return

        for action in self.action_provider.get_global_actions(self):
            if not action.shortcut:
                continue
            shortcut = QShortcut(
                QKeySequence(action.shortcut),
                self
            )

            shortcut.activated.connect(
                lambda a=action:
                self.action_provider.execute_action(
                    self.current_node(),
                    a
                )
            )
            self.shortcuts.append(shortcut)
            print("registered", action.shortcut)

    # --------------------------------------------------
    # Autocomplete
    # --------------------------------------------------
    def clear_path_options(self):
        self.current_matches = []
        self.option_popup.clear()
        self.option_popup.hide()

    def show_current_options(self):

        if not self.current_matches:
            self.option_popup.hide()
            return

        # options = [
        #     self.provider.get_option_display_text(path)
        #     for path in self.current_matches
        # ]
        options=self.provider.get_options_list(self.path_edit.text())
        self.show_options(options)

    def on_path_text_changed(self, text):

        if not self.provider:
            return

        if not text:
            self.option_popup.hide()
            return

        completed, options, matches = (
            self.provider.get_autocomplete_data(text)
        )

        self.current_matches = matches
        self.current_completion = completed

        # Show suggestions
        self.show_options(options)

    def complete_path_from_popup(self):
        text = self.path_edit.text()
        if not self.current_matches:
            return
        completed, options, matches = (
            self.provider.get_autocomplete_data(text)
        )
        if len(matches) == 1:
            new_text = completed
        else:
            new_text = completed
        self.path_edit.setText(new_text)
        # Recalculate suggestions for the newly completed text
        completed, options, matches = (
            self.provider.get_autocomplete_data(new_text)
        )

        self.current_matches = matches
        self.current_completion = completed

        self.show_options(options)

    def autocomplete(self):
        if not self.provider or not self.path_edit:
            return
        old_txt = self.path_edit.text()
        txt = self.provider.autocomplete_path(old_txt)
        self.path_edit.setText(txt)
    
    def _update_tv_from_path(self, text):
        if not self.provider:
            return
        self.user_typing = True
        valid_path, mount, path_nm = self.provider.get_valid_path_from_text(text)
        if not valid_path:
            return
        parts = self.provider.path_to_list(valid_path)
        if len(parts) == 0:
            return
        #self.lazyLoading.emit(True)
        try:
            #print("Parts, mount, path nm", parts, mount, path_nm)
            current = self.t_m.root
            for child in current.children:
                nname = self.provider.normalize_path(child.name)
                if not isinstance(nname,str) or not isinstance(mount,str):
                    continue
                if nname == mount or nname.lower() == mount.lower():
                    current = child
                    break

            for part in parts:
                # Ensure loaded
                if not current.loaded and self.model.lazy_loader:
                    self.model.lazy_loader(current)
                found = self.t_m.find_child_name(current, part)

                # Stop at last valid node
                if found is None:
                    break

                # Expand tree
                idx = self.model.get_index_from_node(found)

                if idx.isValid():
                    self.tree.expand(idx)

                current = found

            # Highlight current location
            idx = self.model.get_index_from_node(current)
            if idx.isValid():
                self.tree.setCurrentIndex(idx)
                self.tree.scrollTo(idx)
        finally:
            # self.lazyLoading.emit(False)
            pass
    
    def set_current_node(self, node: TreeNode):
        idx = self.model.get_index_from_node(node)
        if not idx.isValid():
            return
        self.tree.setCurrentIndex(idx)
        self.tree.scrollTo(idx)
    
    def expand_to_node(self, node: TreeNode):
        for parent in node.get_bloodline()[1:-1]:
            idx = self.model.get_index_from_node(parent)
            if idx.isValid():
                self.tree.expand(idx)
        self.set_current_node(node)

    # --------------------------------------------------
    # Pop up list
    # --------------------------------------------------
    def _option_selected(self, item):
        if not self.path_edit:
            return
        txt = item.text()
        self.path_edit.setText(txt)
        self.option_popup.hide()
        self._update_tv_from_path(txt)

    def show_options(self, options):
        if not self.path_edit:
            return
        self.option_popup.clear()
        if not options:
            self.option_popup.hide()
            return

        current_path = self.path_edit.text()
        for option in options:
            path = self.provider.get_option_path(current_path, option)
            item = QListWidgetItem(option)
            item.setData(Qt.ItemDataRole.UserRole, path)
            self.optionspopup_provider.add_icon_to_item(
                item, option, path
            )
            self.option_popup.addItem(item)

        # Get global position below the input
        pos = self.path_edit.mapToGlobal(
            self.path_edit.rect().bottomLeft()
        )

        # Calculate popup dimensions
        rows = min(len(options), 8)
        row_height = self.option_popup.sizeHintForRow(0)
        width = self.path_edit.width()
        height = rows * row_height + 4

        self.option_popup.setGeometry(
            pos.x(),
            pos.y() + 2,
            width,
            height
        )

        self.option_popup.setCurrentRow(0)
        self.option_popup.show()
        self.option_popup.raise_()
    
    def _option_text_selected(self, txt):
        if not self.path_edit:
            return
        self.option_popup.hide()
        current = self.path_edit.text()
        path = self.provider.get_option_path(current, txt)


        # path = self.provider.normalize_selected_option(path)
        if self.provider.should_append_separator(path):
            path = self.provider.append_path_separator(path)
        self.clear_path_options()

        self.path_edit.setText(path)
        self.path_edit.setFocus()
        self.path_edit.setCursorPosition(len(path))

        self._path_changed(path)
    
    def eventFilter(self, obj, event):
        if obj == self.path_edit and event.type() == QEvent.Type.KeyPress:
            key = event.key()

            # TAB: autocomplete
            if key == Qt.Key.Key_Tab:

                if self._tab_pressed:
                    # Second TAB: show suggestions
                    self._update_current_matches()
                    self.show_current_options()
                    self._tab_pressed = False

                else:
                    # First TAB: autocomplete
                    self._tab_pressed = True
                    self.autocomplete()

                event.accept()
                return True

            # Any other key resets the TAB sequence
            self._tab_pressed = False

            # ENTER: show choices if multiple matches exist
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                if self.option_popup.isVisible():
                    return False

                if len(self.current_matches) > 1:
                    self.show_current_options()
                    event.accept()
                    return True

                # Otherwise, navigate to the entered path
                self._update_tv_from_path(self.path_edit.text())

                event.accept()
                return True

            # DOWN: open suggestion list
            if key == Qt.Key.Key_Down:
                self._update_current_matches()
                if self.current_matches:
                    self.show_current_options()
                    self.option_popup.setFocus()
                    self.option_popup.setCurrentRow(0)

                event.accept()
                return True

            # ESC: close popup
            if key == Qt.Key.Key_Escape:

                self.option_popup.hide()
                self.path_edit.setFocus()
                self.path_edit.setCursorPosition(len(self.path_edit.text()))

                event.accept()
                return True

        return super().eventFilter(obj, event)

    # def keyPressEvent(self, event):
    #     if (self.path_edit
    #         and self.path_edit.hasFocus()
    #         and self.option_popup.isVisible()
    #     ):

    #         if event.key() == Qt.Key.Key_Down:
    #             self.option_popup.setFocus()
    #             self.option_popup.setCurrentRow(0)

    #             event.accept()
    #             return

    #     super().keyPressEvent(event)

    def columnCount(self, parent=QModelIndex()):
        return 1 + len(self.config.extra_columns)
    
    def headerData(
        self,
        section,
        orientation,
        role=Qt.ItemDataRole.DisplayRole,
    ):
        if orientation == Qt.Orientation.Horizontal:
            if role == Qt.ItemDataRole.DisplayRole:
                if section == 0:
                    return "Name"

                extra_columns = self.config.extra_columns
                extra_index = section - 1

                if 0 <= extra_index < len(extra_columns):
                    return extra_columns[extra_index].title

        return super().headerData(section, orientation, role)
    
    # # --------------------------------------------------
    # # Filters
    # # --------------------------------------------------

    def setup_filter_widget(self):
        self.filter_provider = self.config.filter_provider
        self.filter_widget = self.filter_provider.create_widget(
            self, self.t_m
        )
        self.model.set_filter_provider(self.filter_provider)
        self.filter_widget.setVisible(self.config.show_filter)
        if self.config.lazy_loading:
            lazy = self.config.lazy_loader
            self.filter_widget.filter_helper.default_filtered_ids = lazy.filtered_ids

        self.connect_filter_widget()

    def connect_filter_widget(self):
        if self.filter_widget is None:
            return
        self.model.hideFiltered.connect(
            self.do_hide_filtered
        )
        self.filter_widget.filteredVisibility.connect(
            self.hide_filtered
        )

        self.filter_widget.filtersChanged.connect(
            self.filter_service_apply)

        self.filter_widget.applyRequested.connect(
            self.filter_service_apply)

        self.filter_widget.expressionChanged.connect(
            self.filter_service_apply)
    
    def filter_service_apply(self,do_refresh=True):
        self.expanding_many=self.action_provider.expanding_many 
        #or self.lazyLoading.expanding_many
        if self.expanding_many:
            return
        self.filter_provider.widget.clear_visibility()
        hidden_id_list,_=self.filter_provider.apply_from_widget(self.t_m)
        self.do_hide_filtered()
        if self.config.lazy_loading:
            lazy = self.config.lazy_loader
            lazy.hidden=hidden_id_list
        if do_refresh:
            self.refresh()
    
    def filter_service_apply_to_node(self,node:TreeNode,do_refresh=True):
        self.filter_provider.widget.clear_visibility()
        hidden_id_list,_=self.filter_provider.apply_from_widget_to_node(node,self.t_m)
        if self.config.lazy_loading:
            lazy = self.config.lazy_loader
            lazy.hidden=hidden_id_list
        if do_refresh:
            self.refresh()

    def hide_filtered(self, hide: bool):
        self.hide_filtered_state = hide
        self.set_nodes_hidden_in_treeview(self.t_m.root)

    def do_hide_filtered(self):
        self.filter_provider.widget.set_visibility()
    
    def set_nodes_hidden_in_treeview(self, node: TreeNode):
        index = self.model.get_index_from_node(node)
        if index.isValid():
            hidden = self.model.is_node_visibly_hidden(node)
            # Browser visibility
            if self.hide_files_state and node.i_am == "file":
                hidden = True
            # Filter visibility
            if self.hide_filtered_state and node.filtered:
                hidden = True
            self.tree.setRowHidden(
                index.row(),
                index.parent(),
                hidden
            )
        for ch_node in node.children:
            self.set_nodes_hidden_in_treeview(ch_node)
        
    # def set_filtered_nodes_hidden_in_treeview(self, node: TreeNode, hide:bool):
    #     index = self.model.get_index_from_node(node)
    #     if index.isValid():
    #         hidden = self.model.is_node_visibly_hidden(node)
    #         hidden = not hidden and node.filtered and hide
    #         self.tree.setRowHidden(
    #             index.row(),
    #             index.parent(),
    #             hidden
    #         )
    #     for ch_node in node.children:
    #         self.set_filtered_nodes_hidden_in_treeview(ch_node, hide)
    
    # def set_file_nodes_hidden_in_treeview(self, node: TreeNode, hide:bool):
    #     index = self.model.get_index_from_node(node)
    #     if index.isValid():
    #         hidden = self.model.is_node_visibly_hidden(node)
    #         hidden = not hidden and node.i_am == "file" and hide
    #         self.tree.setRowHidden(
    #             index.row(),
    #             index.parent(),
    #             hidden
    #         )
    #     for ch_node in node.children:
    #         self.set_file_nodes_hidden_in_treeview(ch_node, hide)
    
    

