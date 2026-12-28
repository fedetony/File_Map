# repeated_duplicate_dialog.py
from datetime import datetime
from PyQt6 import QtCore, QtGui, QtWidgets
from widgets.class_qt_map_progress import QtMapProgress

from PyQt6 import QtCore, QtGui, QtWidgets

from controllers.class_filemap_cli_manager import FileMapCliManager
from controllers.mapping_worker_thread import WorkerManager
from functional.class_icons import Icons
from functional.class_text_renderer import TextRenderer

from widgets.class_explorer_tree_widget import *

NODE_HIDDEN_PROPERTIES = {
    "parent",
    "children",
}

from enum import Enum

class GroupState(Enum):
    SINGLE_SELECTED = "🟢"       # Exactly one selected
    NONE_SELECTED = "🔴"         # None selected
    PARTIALLY_SELECTED = "🟡"    # More than one, but not all selected
    ALL_SELECTED = "⚪"          # All selected
    NOT_LOADED = "🔵"            # Not loaded / unknown

from dataclasses import dataclass

@dataclass
class RepDupStats:

    # Group identification
    md5: str = ""
    
    # Group statistics
    total_groups: int = 0
    loaded_groups: int = 0
    unloaded_groups: int = 0
    occurrences: int = 0
    locations: int = 0
    size: int = 0
    potential_save: int = 0

    # Selection statistics
    selected: int = 0
    unselected: int = 0
    selected_size: int = 0

    # Current node statistics
    files: int = 0
    folders: int = 0
    quantity: int = 0
    node_size: int = 0

class RepeatedDuplicateResultDialog(QtWidgets.QDialog): 
    """
    Presents the result of find_repeated_duplicates_in_map().

    The calculation itself is performed elsewhere.

    Expected result format:

        {
            md5: [
                (db_map_pair_index, record_id),
                (db_map_pair_index, record_id),
                ...
            ],
            ...
        }

    The dialog is responsible only for presentation and selection.
    """

    refresh_mapping_tree = QtCore.pyqtSignal()
    mapping_is_running_signal = QtCore.pyqtSignal()
    mapping_is_not_running_signal = QtCore.pyqtSignal()
    dialog_exit = QtCore.pyqtSignal(str)

    def __init__(
        self,
        fmap: FileMapCliManager,
        db_map_pair_list: list,
        result: list,
        mode: str,
        worker_manager: WorkerManager = None,
        parent=None,
    ):
        super().__init__(parent)

        self.fmap = fmap
        self.db_map_pair_list = db_map_pair_list
        self.groups = result or {} # list of dicts md5 -> [(db_map_index, record_id), ...]
        self.mode = mode.lower()
        self.worker_manager = worker_manager

        self.icons = Icons()
        self.text_renderer = TextRenderer()

        self.stats = RepDupStats()
        self.msg_box = MsgBoxHelper()

        # ----------------------------------------------------------
        # Internal state
        # ----------------------------------------------------------
        # Ordered list of MD5s.
        # Useful because dict ordering becomes the presentation order.
        self.group_md5_list = list(self.groups.keys())

        # Current group selected in the table.
        self.current_group_index = None
        self.current_group_md5 = None
        self.selection_policy = "none"
        self.on_click_selection_policy = False

        # Selection state.
        #
        # Key:
        #     (db_map_index, record_id)
        #
        # Value:
        #     True  -> selected for removal
        #     False -> kept
        #
        # Initially empty because defaults can be applied later.
        self.selected_occurrences = set()

        self.resize(1500, 950)
        styles_dict={
            "explorer_style":RepDupExplorerStyle(), # text, tooltips, icons
            "tree_style":RepDupTreeStyle(), # role formatting by node, treemana
        }
        self.setter= RepeatedDuplicateSetter(self.fmap,
                                             self.db_map_pair_list,
                                             {"mode":self.mode},
                                             self.groups,
                                             rep_dup_result_dbmap_pair=None,
                                             lazy_defaults=None,
                                             styles_dict=styles_dict,
                                             parent=self
                                             )

        self.build_ui()
        self.results_etw.show_filter_widget(self.is_filter_showing)
        self.populate_table()

    # ==============================================================
    # UI
    # ==============================================================

    def build_ui(self):
        mode_ui = {
            "repeated": ("find repeated", "<b>Repeated Files</b> — "
                "Same MD5, different folders."),
            "duplicates": ("find duplicates", "<b>Duplicate Files</b> — "
                "Same MD5, same folder, different filenames."),
        }

        icon_name, title_text = mode_ui.get(self.mode.lower(),
            ("???",f"xxx"))
        
        self.setWindowTitle(
            "Repeated Files" if self.mode == "repeated"
            else "Duplicate Files"
        )
        self.setWindowIcon(self.icons.icon(icon_name))

        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(8)

        # ==========================================================
        # Header
        # ==========================================================
        # Header
        header= QtWidgets.QHBoxLayout()
        icon = QtWidgets.QLabel()
        

        self.setWindowIcon(self.icons.icon(icon_name))

        icon.setPixmap(self.icons.icon(icon_name).pixmap(32, 32))
        title = QtWidgets.QLabel(title_text)

        title.setStyleSheet(
            """
            font-size:24px;
            font-weight:bold;
            """
        )
        title.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Preferred,
            QtWidgets.QSizePolicy.Policy.Fixed
        )
        header.addWidget(icon)
        header.addWidget(title)
        header.addStretch(1)

        main_layout.addLayout(header)

        # ==========================================================
        # Toolbar
        # ==========================================================


        toolbar_group = QtWidgets.QGroupBox("Selection")
        toolbar_layout = QtWidgets.QHBoxLayout(toolbar_group)

        self.policy_click = QtWidgets.QCheckBox("Policy on Click")
        self.policy_click.setChecked(self.on_click_selection_policy)
        toolbar_layout.addWidget(self.policy_click)
        self.policy_click.checkStateChanged.connect(
            self._on_policy_click
        )

        self.policy_group = QtWidgets.QButtonGroup(self)
        self.policy_group.setExclusive(True)

        policies = {
            "none": "Manual selection",
            "oldest": "Keep Oldest",
            "newest": "Keep Newest",
            "last": "Keep last",
            "first": "Keep first",
            "exlast": "Keep All but last",
            "exfirst": "Keep All but first",
            "all": "Keep All",
        }

        for key, label in policies.items():
            button = QtWidgets.QRadioButton(label)
            self.policy_group.addButton(button)
            button.setProperty("policy", key)
            toolbar_layout.addWidget(button)

            if key == "none":
                button.setChecked(True)

        self.policy_group.buttonToggled.connect(
            self._on_policy_changed
        )

        self.btn_keep_newest = QtWidgets.QPushButton("Keep Newest")
        self.btn_keep_oldest = QtWidgets.QPushButton("Keep Oldest")

        self.btn_select_all = QtWidgets.QPushButton("Select All")
        self.btn_select_none = QtWidgets.QPushButton("Select None")
        self.btn_invert = QtWidgets.QPushButton("Invert Selection")

        # toolbar_layout.addWidget(self.btn_keep_newest)
        # toolbar_layout.addWidget(self.btn_keep_oldest)

        # toolbar_layout.addSpacing(20)

        # toolbar_layout.addWidget(self.btn_select_all)
        # toolbar_layout.addWidget(self.btn_select_none)
        # toolbar_layout.addWidget(self.btn_invert)

        toolbar_layout.addStretch(1)

        main_layout.addWidget(toolbar_group)

        # ==========================================================
        # Results splitter
        # ==========================================================

        results_splitter = QtWidgets.QSplitter(
            QtCore.Qt.Orientation.Vertical
        )

        # ----------------------------------------------------------
        # Group table
        # ----------------------------------------------------------

        table_group = QtWidgets.QGroupBox(
            "Groups"
        )

        table_layout = QtWidgets.QVBoxLayout(table_group)

        self.results_table = QtWidgets.QTableView()

        self.results_table.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.results_table.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection #SingleSelection
        )

        self.results_table.setSortingEnabled(True)
        self.results_table.setAlternatingRowColors(True)
        self.results_table.verticalHeader().setVisible(False)

        self.results_table.setEditTriggers(
            QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.results_table.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows
        )

        table_layout.addWidget(self.results_table)

        
        # ----------------------------------------------------------
        # File tree
        # ----------------------------------------------------------
        tree_group = QtWidgets.QGroupBox()
        tree_layout = QtWidgets.QVBoxLayout(tree_group)

        # Header
        self.files_header = QLabel(
            f"{TEXT_ICONS['selected']}  Selected to KEEP"
        )
        self.files_header.setStyleSheet("""
            QLabel {
                font-size: 15px;
                font-weight: bold;
                color: #72D6A0;
                padding: 4px 2px;
            }
        """)
        self.files_header.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Preferred,
            QtWidgets.QSizePolicy.Policy.Fixed,
            )
        self.files_header.setFixedHeight(self.files_header.sizeHint().height())

        tree_layout.addWidget(self.files_header, 0)

        # Splitter: file tree + properties
        result_properties_splitter = QtWidgets.QSplitter(
            QtCore.Qt.Orientation.Horizontal
        )

        # Explorer widget
        self.results_etw = ExplorerTreeWidget(self.setter.config)
        self.results_tree = self.results_etw.tree
        # # self.results_etw.actionEvaluated.connect(self.on_action_evaluated)
        # self.results_etw.exportRequested.connect(self.on_export_requested)
        # self.results_etw.exportFormatChanged.connect(self.on_export_format_changed)

        # self.results_etw.lazyLoading.connect(self.on_lazy_loading)
        
        
        self.results_etw.currentSelectionChanged.connect(self._on_tree_selection_changed)
        self.results_etw.filtersApplied.connect(self.filters_applied)
        # # Exporter widget
        # self._set_export_default_configuration()


        self.results_tree.setAlternatingRowColors(True)
        self.results_tree.setUniformRowHeights(False)

        # Properties tree
        self.properties_tree = QtWidgets.QTreeWidget()
        self.properties_tree.setHeaderLabels(["Property", "Value"])
        self.properties_tree.setAlternatingRowColors(True)

        self.ptv = PropertiesTreeWidget(
            self.fmap,
            self.properties_tree,
            parent=self,
            set_statistics_callback=self._set_statistics_node,
        )

        self.results_etw.nodeClicked.connect(
            self.ptv._show_node_properties
        )

        # Add widgets to splitter
        result_properties_splitter.addWidget(self.results_etw)
        result_properties_splitter.addWidget(self.properties_tree)
        result_properties_splitter.setSizes([600, 300])

        # Add splitter below header
        tree_layout.addWidget(result_properties_splitter)

        # Add group to the main splitter
        results_splitter.addWidget(table_group)
        results_splitter.addWidget(tree_group)
        results_splitter.setSizes([350, 500])

        main_layout.addWidget(results_splitter, 1)

        # ==========================================================
        # Summary
        # ==========================================================
        summary_group = QtWidgets.QGroupBox("Selection Summary")
        summary_layout = QtWidgets.QHBoxLayout(summary_group)
        self.lbl_groups = QtWidgets.QLabel("Groups: 0")
        self.lbl_loaded_groups = QtWidgets.QLabel("Loaded: 0")
        self.lbl_unloaded_groups = QtWidgets.QLabel("Unloaded: 0")
        self.lbl_occurrences = QtWidgets.QLabel("Occurrences: 0")
        self.lbl_selected = QtWidgets.QLabel(f"{TEXT_ICONS['success']} Keep: 0")
        self.lbl_unselected = QtWidgets.QLabel(f"{TEXT_ICONS['error']} Remove: 0")
        self.lbl_space = QtWidgets.QLabel("Selected Space: 0 B")
        self.lbl_potential = QtWidgets.QLabel("Potential Save: 0 B")
        
        self.lbl_node_files = QtWidgets.QLabel("Files: 0")
        self.lbl_node_folders = QtWidgets.QLabel("Folders: 0")
        self.lbl_node_quantity = QtWidgets.QLabel("Quantity: 0")
        self.lbl_node_size = QtWidgets.QLabel("Size: 0")

        summary_layout.addWidget(self.lbl_groups)
        summary_layout.addWidget(self.lbl_loaded_groups)
        summary_layout.addWidget(self.lbl_unloaded_groups)
        summary_layout.addSpacing(20)

        summary_layout.addWidget(self.lbl_occurrences)
        summary_layout.addSpacing(20)

        summary_layout.addWidget(self.lbl_selected)
        summary_layout.addWidget(self.lbl_unselected)
        summary_layout.addSpacing(20)

        summary_layout.addWidget(self.lbl_space)
        summary_layout.addSpacing(20)

        summary_layout.addWidget(self.lbl_potential)
        
        summary_layout.addStretch(1)

        summary_layout.addWidget(self.lbl_node_files)
        summary_layout.addSpacing(20)

        summary_layout.addWidget(self.lbl_node_folders)
        summary_layout.addSpacing(20)

        summary_layout.addWidget(self.lbl_node_quantity)
        summary_layout.addSpacing(20)

        summary_layout.addWidget(self.lbl_node_size)
        summary_layout.addSpacing(20)

        
        main_layout.addWidget(summary_group)

        # ==========================================================
        # Buttons
        # ==========================================================

        button_layout = QtWidgets.QHBoxLayout()
        self.btn_create_keeprem_maps = QtWidgets.QPushButton("Create Keep/Remove Maps")

        self.btn_export = QtWidgets.QPushButton("Export")
        self.toggle_filters = QtWidgets.QToolButton()
        self.toggle_filters.setIcon(self.icons.icon("filtersolid","blue"))
        self.toggle_filters.setAutoRaise(True)
        self.toggle_filters.setEnabled(True)
        self.toggle_filters.setFixedWidth(32)
        self.toggle_filters.setToolTip("Enable/disable Filters")
        self.toggle_filters.clicked.connect(self.apply_filters)
        
        self.filter_button = QtWidgets.QPushButton("Filter Tree")
        self.filter_button.setIcon(self.icons.icon("eye solid","#1c71d8"))
        self.is_filter_showing = False
        self.filter_button.clicked.connect(self._toggle_filter_show)

        self.btn_close = QtWidgets.QPushButton("Close")
        button_layout.addWidget(self.toggle_filters)
        button_layout.addWidget(self.filter_button)
        button_layout.addWidget(self.btn_export)
        button_layout.addSpacing(30)
        button_layout.addWidget(self.btn_create_keeprem_maps)
        

        button_layout.addStretch(1)

        button_layout.addWidget(self.btn_close)

        main_layout.addLayout(button_layout)

        # ==========================================================
        # Signals
        # ==========================================================

        self.btn_create_keeprem_maps.clicked.connect(self._create_keepremove_maps)
        self.results_table.clicked.connect(self._on_group_clicked)
        self.results_table.doubleClicked.connect(self._on_group_double_clicked)
        self.btn_select_all.clicked.connect(self._select_all)
        self.btn_select_none.clicked.connect(self._select_none)
        self.btn_invert.clicked.connect(self._invert_selection)
        self.btn_keep_newest.clicked.connect(self._keep_newest)
        self.btn_keep_oldest.clicked.connect(self._keep_oldest)
        self.btn_close.clicked.connect(self.reject)

    # ==============================================================
    # Table
    # ==============================================================
    def populate_table(self):
        self.results_table.setContextMenuPolicy(
            QtCore.Qt.ContextMenuPolicy.CustomContextMenu
        )

        self.results_table.customContextMenuRequested.connect(
            self._show_groups_context_menu
        )
        self.table_model = RepeatedDuplicateTableModel(
            self.groups, self.mode, 
            self.results_etw.t_m 
            ,self
        )
        
        self.table_proxy = QtCore.QSortFilterProxyModel(self)
        self.table_proxy.setSourceModel(self.table_model)

        # Use raw values for sorting, formatted values for display.
        self.table_proxy.setSortRole(
            RepeatedDuplicateTableModel.SortRole
        )

        self.results_table.setModel(self.table_proxy)
        self.results_table.setSortingEnabled(True)
    
        self.results_table.setColumnWidth(RepeatedDuplicateTableModel.COL_GROUP, 70)
        self.results_table.setColumnWidth(RepeatedDuplicateTableModel.COL_MD5, 260)
        self.results_table.setColumnWidth(RepeatedDuplicateTableModel.COL_OCCURRENCES,110)
        self.results_table.setColumnWidth(RepeatedDuplicateTableModel.COL_LOCATIONS, 100)
        self.results_table.setColumnWidth(RepeatedDuplicateTableModel.COL_SIZE, 100)
        self.results_table.setColumnWidth(RepeatedDuplicateTableModel.COL_POTENTIAL, 140)

        # Assign Delegate
        self.results_table.setItemDelegateForColumn(
            RepeatedDuplicateTableModel.COL_GROUP,
            GroupStateDelegate(self.results_table)
        )

        self.lbl_groups.setText(f"Groups: {len(self.groups):,}")
        self.lbl_loaded_groups.setText("Loaded: 0")
        self.lbl_unloaded_groups.setText(f"Unloaded: {len(self.groups)}")

        total_occurrences = sum(
            len(items)
            for items in self.groups.values()
        )

        self.lbl_occurrences.setText(f"Occurrences: {total_occurrences:,}")
        self._refresh_selection_summary()
        self._clear_node_statistics()
    
    def get_md5_node_state(self, node: TreeNode) -> GroupState:
        if not node.loaded:
            return GroupState.NOT_LOADED

        total = len(node.children)
        selected = node.selected_count

        if total == 0:
            return GroupState.NOT_LOADED

        if selected == 0:
            return GroupState.NONE_SELECTED

        if selected == 1:
            return GroupState.SINGLE_SELECTED

        if selected == total:
            return GroupState.ALL_SELECTED

        if selected > 1:
            return GroupState.PARTIALLY_SELECTED

        return GroupState.NOT_LOADED
    
    def _show_groups_context_menu(self, pos):
        index = self.results_table.indexAt(pos)

        if index.isValid() and not self.results_table.selectionModel().isSelected(index):
            self.results_table.selectRow(index.row())

        menu = QtWidgets.QMenu(self.results_table)

        act_none = menu.addAction(f"{GroupState.NONE_SELECTED.value} Keep None (Clear selection)")
        act_all = menu.addAction(f"{GroupState.ALL_SELECTED.value} Keep All")
        menu.addSeparator()
        act_policy = menu.addAction(f"{TEXT_ICONS['folder_sync']} Apply current selection policy")
        menu.addSeparator()
        act_unload = menu.addAction(f"{GroupState.NOT_LOADED.value} Unload Group")

        action = menu.exec(
            self.results_table.viewport().mapToGlobal(pos)
        )

        if action is None:
            return

        if action == act_none:
            self._apply_policy_to_selected_groups("none")

        elif action == act_all:
            self._apply_policy_to_selected_groups("all")

        elif action == act_policy:
            self._apply_policy_to_selected_groups(self.selection_policy)
        
        elif action == act_unload:
            self._apply_unload_to_selected_groups()

    # ==============================================================
    # Tree -> Table
    # ==============================================================
    def _on_tree_selection_changed(self, nodes_list):

        if not self.current_group_md5:
            return

        self._refresh_group_table(self.current_group_md5)
    
    def _refresh_group_table(self, md5):

        self.table_model.refresh_group(md5)

        section = self.results_table.horizontalHeader().sortIndicatorSection()
        order = self.results_table.horizontalHeader().sortIndicatorOrder()

        self.table_proxy.sort(section, order)

        # Find the group's new position
        source_row = self.table_model.md5_list.index(md5)

        source_index = self.table_model.index(
            source_row,
            RepeatedDuplicateTableModel.COL_GROUP
        )

        proxy_index = self.table_proxy.mapFromSource(source_index)

        if proxy_index.isValid():
            self.results_table.selectRow(proxy_index.row())
            self.results_table.scrollTo(proxy_index)
    
    def _get_selected_group_nodes(self):
        selection_model = self.results_table.selectionModel()

        rows = selection_model.selectedRows()

        nodes = []

        for proxy_index in rows:
            source_index = self.table_proxy.mapToSource(proxy_index)

            md5 = self.table_model.md5_for_row(source_index.row())

            if md5 is None:
                continue

            node_list = self.results_etw.t_m.get_nodes_by_attribute(
                "path", md5
            )

            if node_list:
                nodes.append(node_list[0])

        return nodes
    
    def _set_selected_group_nodes(self, node_list):
        selection_model = self.results_table.selectionModel()

        selection_model.clearSelection()

        for node in node_list:
            md5 = node.path

            source_row = self.table_model.row_for_md5(md5)

            if source_row is None:
                continue

            source_index = self.table_model.index(
                source_row,
                self.table_model.COL_GROUP
            )

            proxy_index = self.table_proxy.mapFromSource(source_index)

            if not proxy_index.isValid():
                continue

            selection_model.select(
                proxy_index,
                QtCore.QItemSelectionModel.SelectionFlag.Select
                | QtCore.QItemSelectionModel.SelectionFlag.Rows
            )
    
    

    # ==============================================================
    # Table -> Tree
    # ==============================================================
    
    def _on_group_clicked(self, proxy_index: QtCore.QModelIndex):
        if not proxy_index.isValid():
            return

        source_index = self.table_proxy.mapToSource(proxy_index)
        md5 = self.table_model.md5_for_row(source_index.row())

        if md5 is None:
            return

        self.current_group_index = source_index.row()
        self.current_group_md5 = md5

        node_list=self.results_etw.t_m.get_nodes_by_attribute("path",md5)
        
        if node_list:
            node = node_list[0]
            if not node.loaded:                
                self._apply_selection_policy(node)
            if self.on_click_selection_policy:
                self._clear_group_selection(node)
                self._set_selected_group_nodes([node])
                self._apply_policy_to_selected_groups(self.selection_policy)
            self.results_etw.expand_node(node)
            self.results_etw.set_current_node(node)
            self._set_statistics_node(node)

    def _on_group_double_clicked(self,index: QtCore.QModelIndex):
        self.results_tree.collapseAll()
        self._on_group_clicked(index)
   
    def _apply_selection_policy(self, node: TreeNode):
        # "none": Manual selection
        if self.selection_policy == "none":
            return

        tm = self.results_etw.t_m
        self.results_etw.load_node(node)

        id_cre_dt = {}
        
        for child in node.children:
            if child.i_am == "file":
                info_dict = self.ptv._parse_node_info(child)
                
                if self.mode == "repeated":
                    fp = info_dict.get("md5", "")
                    dt_str = info_dict.get("dt_file_created", "")

                else:
                    fp = info_dict.get("filepath", "")
                    dt_str = info_dict.get("dt_file_created", "")

                try:
                    dt_c = datetime.fromisoformat(dt_str)
                except (ValueError, TypeError):
                    continue

                clist = id_cre_dt.setdefault(fp, [])
                clist.append((child.id, dt_c))
            else:
                self._apply_selection_policy(child)

        # "all": Keep All
        if self.selection_policy == "all":
            for clist in id_cre_dt.values():
                for an_id, _ in clist:
                    file_node = tm.get_node_by_id(an_id)
                    if file_node:
                        tm.set_selected(file_node, True)
            return

        # "oldest": Keep Oldest
        if self.selection_policy == "oldest":
            for clist in id_cre_dt.values():
                if clist:
                    oldest_id, _ = min(clist, key=lambda x: x[1])
                    oldest_node = tm.get_node_by_id(oldest_id)

                    if oldest_node:
                        tm.set_selected(oldest_node, True)
            return

        # "newest": Keep Newest
        if self.selection_policy == "newest":
            for clist in id_cre_dt.values():
                if clist:
                    newest_id, _ = max(clist, key=lambda x: x[1])
                    newest_node = tm.get_node_by_id(newest_id)

                    if newest_node:
                        tm.set_selected(newest_node, True)
            return
        
        # Selection policies based on list position
        if self.selection_policy in ("last", "first", "exlast", "exfirst"):
            for clist in id_cre_dt.values():
                if not clist:
                    continue

                if self.selection_policy == "last":
                    keep_list = clist[-1:]

                elif self.selection_policy == "first":
                    keep_list = clist[:1]

                elif self.selection_policy == "exlast":
                    keep_list = clist[:-1]

                elif self.selection_policy == "exfirst":
                    keep_list = clist[1:]

                for an_id, _ in keep_list:
                    file_node = tm.get_node_by_id(an_id)

                    if file_node:
                        tm.set_selected(file_node, True)

            return
    
    def _apply_policy_to_selected_groups(self, policy):
        tm = self.results_etw.t_m

        old_policy = self.selection_policy
        self.selection_policy = policy

        try:
            node=None
            for node in self._get_selected_group_nodes():
                
                # Make sure descendants are available
                self.results_etw.load_node(node)

                # Clear previous selections first
                self._clear_group_selection(node)

                # Apply requested policy
                self._apply_selection_policy(node)

            if node:
                self._set_statistics_node(node)

        finally:
            self.selection_policy = old_policy

        self.results_table.viewport().update()
        
    
    
    def _apply_unload_to_selected_groups(self):
        tm = self.results_etw.t_m
        node=None
        for node in self._get_selected_group_nodes():

            if not node.loaded:
                continue
            self._clear_group_selection(node)
            self.results_etw.collapse_node(node)
            for child in node.children:
                tm.remove_node(child)
            self.results_etw.model.remove_children(node)

            node.loaded = False
            

        self.results_etw.refresh()
        self.results_table.viewport().update()
        if node:
            self._set_statistics_node(node)
    
    def _clear_group_selection(self, node):
        tm = self.results_etw.t_m

        def visit(parent):
            for child in parent.children:
                if child.i_am == "file":
                    tm.set_selected(child, False)
                else:
                    visit(child)

        visit(node)
        self._set_statistics_node(node)

    # ==============================================================
    # Tree
    # ==============================================================

    def on_selection_changed(self,nodes_list):
        if isinstance(nodes_list,list) and len(nodes_list)>0:
            node=nodes_list[0]
            if isinstance(node,TreeNode):
                self._set_statistics_node(node)

    def get_group_stats(self, md5) -> RepDupStats:
        stats = RepDupStats()

        stats.md5 = md5
        stats.occurrences = len(self.groups[md5])

        # Retrieve remaining values through your existing
        # database access mechanisms.

        return stats

        
    

    # ==============================================================
    # Selection
    # ==============================================================

    def _select_all(self):
        for md5, occurrences in self.groups.items():
            for occurrence in occurrences:
                self.selected_occurrences.add(occurrence)
        self._refresh_selection_summary()

    def _select_none(self):
        self.selected_occurrences.clear()
        self._refresh_selection_summary()

    def _invert_selection(self):
        all_occurrences = {
            occurrence
            for occurrences in self.groups.values()
            for occurrence in occurrences
        }
        self.selected_occurrences.symmetric_difference_update(
            all_occurrences)

        self._refresh_selection_summary()

    # ==============================================================
    # Default policies
    # ==============================================================

    def _on_policy_click(self,checked):
        self.on_click_selection_policy=self.policy_click.isChecked()

    def _on_policy_changed(self, button, checked):
        if not checked:
            return

        self.selection_policy = button.property("policy")
        
    def _keep_newest(self):
        """
        Placeholder.

        This should eventually use the file metadata loaded
        from the database.
        """

        pass

    def _keep_oldest(self):
        """
        Placeholder.

        This should eventually use the file metadata loaded
        from the database.
        """

        pass

    # ==============================================================
    # Statistics
    # ==============================================================

    def _refresh_selection_summary(self):
        self._clear_node_statistics()
        self._update_statistics_labels()
    
    def _clear_node_statistics(self):
        self.lbl_node_files.setText("Files: 0")
        self.lbl_node_folders.setText("Folders: 0")
        self.lbl_node_quantity.setText("Quantity: 0")
        self.lbl_node_size.setText("Size: 0 B")
    
    def _set_statistics_node(self, node: TreeNode):

        if not node:
            return

        self.stats.files = node.num_files or 0
        self.stats.folders = node.num_dirs or 0
        self.stats.quantity = node.quantity or 0
        self.stats.node_size = node.size or 0

        info_dict = self.ptv._parse_node_info(node)
        md5 = info_dict.get("md5", "")
        self.stats.md5 = md5

        tm=self.results_etw.t_m
        selected_list=tm.get_nodes_by_attribute("selected",True)
        total_s_size=0
        selected_amount=0
        for sel_node in selected_list:
            if sel_node.i_am == "file":
                selected_amount += 1 
                if sel_node.size:
                    total_s_size+=sel_node.size

        
        self.stats.selected=selected_amount
        self.stats.selected_size=total_s_size      

        total_ns_size=0
        unselected_amount=0
        nselected_list=tm.get_nodes_by_attribute("selected",False)
        for nsel_node in nselected_list:
            if nsel_node.i_am == "file": 
                unselected_amount += 1
                if nsel_node.size:
                    total_ns_size+=nsel_node.size
        
        self.stats.unselected=unselected_amount
        self.stats.potential_save = total_ns_size

        node_list=tm.get_nodes_by_attribute("md5",md5)
        
        path_set=set()
        for m_node in node_list:
            if isinstance(m_node,TreeNode):
                if m_node.i_am == "file":
                    path_set.add(m_node.path)
        
        self.stats.locations = len(path_set)

        # Total groups
        self.stats.total_groups=len(self.groups)

        # loaded groups
        loaded=0
        for lnode in tm.get_loaded_nodes():
            if lnode.i_am == "md5":
                loaded+=1  
        unloaded=0
        for lnode in tm.get_unloaded_nodes():
            if lnode.i_am == "md5":
                unloaded+=1  
        self.stats.loaded_groups = loaded
        self.stats.unloaded_groups = unloaded

        # Total occurrences
        total_occurrences = sum(
            len(occurrences)
            for occurrences in self.groups.values()
        )
        self.stats.occurrences=total_occurrences
    
        self._update_statistics_labels()
    
    def _update_statistics_labels(self):
        self.lbl_occurrences.setText(f"Occurrences: {self.stats.occurrences:,}")
        self.lbl_groups.setText(f"Groups: {self.stats.total_groups:,}")
        self.lbl_loaded_groups.setText(f"Loaded: {self.stats.loaded_groups:,}")
        self.lbl_unloaded_groups.setText(f"Unloaded: {self.stats.unloaded_groups:,}")
        self.lbl_selected.setText(f"{TEXT_ICONS['success']} Keep: {self.stats.selected:,}")
        self.lbl_unselected.setText(f"{TEXT_ICONS['error']} Remove: {self.stats.unselected:,}")
        self.lbl_space.setText(
            f"Selected Space: "
            f"{self.fmap.fm.get_size_str_formatted(self.stats.selected_size)}"
        )
        self.lbl_potential.setText(
            f"Potential Save: "
            f"{self.fmap.fm.get_size_str_formatted(self.stats.potential_save)}"
        )

        self.lbl_node_files.setText(f"Files: {self.stats.files:,}")

        self.lbl_node_folders.setText(
            f"Folders: {self.stats.folders:,}"
        )

        self.lbl_node_quantity.setText(
            f"Quantity: {self.stats.quantity:,}"
        )

        self.lbl_node_size.setText(
            f"Size: {self.fmap.fm.get_size_str_formatted(self.stats.node_size)}"
        )
    

    def _get_loaded_duplicate_list(self):
        tm = self.results_etw.t_m
        root_node = tm.root
        duplicte_list = []

        for md5_node in root_node.children:
            if not md5_node.loaded:
                continue
            if md5_node.i_am != "md5":
                continue
            dup_group = []
            for file_node in md5_node.children:
                if file_node.i_am != "file":
                    continue

                info_dict = self.ptv._parse_node_info(file_node)

                if info_dict:
                    dup_group.append(info_dict)

            if len(dup_group) > 1:
                duplicte_list.append(tuple(dup_group))

        return duplicte_list
    
    def _get_selected_file_ids(self):
        tm = self.results_etw.t_m
        root_node = tm.root
        selected_items = []
        for md5_node in root_node.children:
            if not md5_node.loaded:
                continue
            if md5_node.i_am != "md5":
                continue

            for file_node in md5_node.children:

                if file_node.i_am != "file":
                    continue

                if file_node.selected:
                    info_dict = self.ptv._parse_node_info(file_node)
                    selected_items.append(str(info_dict['id']))

        return selected_items

    
    def _create_keepremove_maps(self):
        """
        Creates KEEP and REMOVE selection maps from loaded duplicate
        groups in the GUI.

        GUI selection semantics:
            - Selected file nodes   -> KEEP
            - Unselected file nodes -> REMOVE

        get_remove_keep_dict() uses the opposite convention:
            - selected_items -> REMOVE
            - remaining items -> KEEP

        Original database IDs are retrieved from the parsed file
        information whenever available. This is important because
        node.db_id may refer to a temporary or cloned database.

        Only loaded MD5 groups are processed, independently for
        each database/map pair.
        """
        tm = self.results_etw.t_m

        # Get loaded MD5 groups.
        loaded_groups = [
            node for node in tm.get_loaded_nodes()
            if node.i_am == "md5"
        ]

        if not loaded_groups:
            return
        created_maps = []
        # Process each database/map independently.
        for db_map_pair in self.db_map_pair_list:
            duplicte_list = []
            remove_items = []
            for md5_node in loaded_groups:
                dup_group = []
                for file_node in md5_node.children:
                    if file_node.i_am != "file":
                        continue
                    # Only files belonging to this database/map.
                    if (file_node.db, file_node.map) != db_map_pair:
                        continue
                    # Retrieve original file information.
                    info_dict = self.ptv._parse_node_info(file_node)
                    if not info_dict:
                        continue
                    dup_group.append(info_dict)
                    # GUI unselected = REMOVE.
                    if not file_node.selected:
                        db_id = info_dict.get("id")
                        # Fallback for incomplete information.
                        if db_id is None:
                            db_id = file_node.db_id
                        if db_id is not None:
                            remove_items.append(str(db_id))

                # Only groups with at least two files are duplicates
                # within this database/map.
                if len(dup_group) > 1:
                    duplicte_list.append(tuple(dup_group))

            if not duplicte_list:
                continue

            # Build the original REMOVE/KEEP dictionary.
            rem_keep_dict = self.fmap.cma.get_remove_keep_dict(
                remove_items,
                duplicte_list
            )

            fm = self.fmap.cma.get_file_map(db_map_pair[0])
            name = self.fmap.cma.format_new_table_name("%_!", db_map_pair[1])

            # Extract REMOVE and KEEP IDs.
            rem_id_list = self._get_id_list_from_rem_keep_dict(
                remove_items,
                duplicte_list,
                'remove',
                rem_keep_dict
            )

            keep_id_list = self._get_id_list_from_rem_keep_dict(
                remove_items,
                duplicte_list,
                'keep',
                rem_keep_dict
            )
            if rem_id_list or keep_id_list:
                try:
                    self.mapping_is_running_signal.emit()            
                    # Create REMOVE map.
                    if rem_id_list:
                        fm.map_an_id_selection(
                            'remove_' + name,
                            db_map_pair[1],
                            rem_id_list,
                            MapType.REMOVE.value
                        )
                        created_maps.append(f'@{db_map_pair} : remove_{name}')

                    # Create KEEP map.
                    if keep_id_list:
                        fm.map_an_id_selection(
                            'keep_' + name,
                            db_map_pair[1],
                            keep_id_list,
                            MapType.KEEP.value
                        )
                        created_maps.append(f'@{db_map_pair} : keep_{name}')
                finally:
                    self.mapping_is_not_running_signal.emit()
                
        
        if created_maps:
            self.refresh_mapping_tree.emit()

            self.msg_box.show(
                title="Selection Maps Created",
                text=f"Successfully created {len(created_maps)} selection map(s).",
                informative_text="The following maps are now available:",
                detailed_text="\n".join(created_maps)
            )
        

    
    def _get_id_list_from_rem_keep_dict(self,selected_items,d_list,a_key='remove',rem_keep_dict=None):
        """Gets an id list of items in rem,keep dictionary

        Args:
            selected_items (_type_): selected items
            d_list (_type_): duplicate list
            a_key (str, optional): 'remove', 'keep' or 'all'. Defaults to 'remove'.
            rem_keep_dict (dict,optional): pass the dictionary if it was already calculated.
        Returns:
            list: id list of items with a_key
        """
        if not rem_keep_dict:
            rem_keep_dict=self.fmap.cma.get_remove_keep_dict(selected_items,d_list)
        id_list=[]
        for _,rem_keep in rem_keep_dict.items():
            id_list=id_list+rem_keep[a_key]
        return id_list
        
    # ==============================================================
    # Public API
    # ==============================================================

    def get_selection(self):
        """
        Returns the selected occurrences.

        Example:

            {
                (0, 161299),
                (0, 161640),
            }
        """

        return set(self.selected_occurrences)
    
    def apply_filters(self):
        if self.results_etw.filter_widget:
            self.results_etw.filter_widget.external_toggle_apply_filters()
    
    def filters_applied(self,is_filter_applied:bool):
        self.is_filter_applied=is_filter_applied
        if is_filter_applied:
            self.toggle_filters.setIcon(
                self.icons.icon("filtersolid","darkgreen"))
        else:
            self.toggle_filters.setIcon(
                self.icons.icon("filtersolid","blue"))

    def _toggle_filter_show(self):
        if self.is_filter_showing:
            self.filter_button.setIcon(self.icons.icon("eye solid","#1c71d8"))
            self.is_filter_showing = False
        else:
            self.filter_button.setIcon(self.icons.icon("eye slash solid", "#1c71d8"))
            self.is_filter_showing = True
        self.results_etw.show_filter_widget(self.is_filter_showing)

    

class PropertiesTreeWidget:
    def __init__(
            self,fmap:FileMapCliManager,
            properties_tree:QtWidgets.QTreeWidget,
            parent=None,
            set_statistics_callback=None,
            ):
        self.parent_widget=parent
        self.fmap=fmap
        self.properties_tree=properties_tree
        self.text_renderer = TextRenderer()
        self.set_statistics_callback = set_statistics_callback
    
    def is_dark_theme(self):
        if self.parent_widget:
            try:
                color = self.parent_widget.palette().color(QtGui.QPalette.ColorRole.Window)
                return color.lightness() < 128
            except AttributeError:
                return False
        return False

    def _show_node_properties(self, node: TreeNode):
        self.properties_tree.clear()
        add_info_at_end=False
        for name, value in vars(node).items():
            if name in NODE_HIDDEN_PROPERTIES:
                continue
            if value is None:
                continue

            if name == "size":
                value = self.fmap.fm.get_size_str_formatted(value)
            if name == "i_am":
                value = TEXT_ICONS.get(value, "") + " " + value

            # Set to strings
            value = self._format_property_value(value)

            # add colors and formats
            if name in ("quantity","num_dirs", "num_files","size"):
                value = "[cyan]" + value +"[/]"
            if name in ("mount","serial") and node.i_exist:
                value = "[bright_green]" + value +"[/]"
            if name in ("mount","serial") and not node.i_exist:
                value = "[red]" + value +"[/]"
            if name in ("map","db") and node.i_exist:
                value = "[magenta]" + value +"[/]"
            if name in ("path","name") and node.i_exist:
                if self.is_dark_theme():
                    value = "[bright_yellow]" + value +"[/]"
                else:
                    value = "[bright_blue]" + value +"[/]"

            if name == "info" and node.i_am == "file":
                add_info_at_end=True        
            else:
                self._add_property(name, value)
                
        if add_info_at_end:   
            info_dict=self._parse_node_info(node)
            self._add_property("Database Properties", "[bright_red]"+"-"*33+"[/]")
            for prop,val in info_dict.items(): 
                val = self._format_db_file_property_value(prop,val,node)
                if prop == "id":
                    prop = "id_in_db"
                self._add_property(prop, val)
        self.properties_tree.resizeColumnToContents(0)
        # set the statistics
        self._set_statistics_node(node)
    
    def _format_property_value(self, value):
        if isinstance(value, bool):
            return "[bold]✓ Yes[/]" if value else "✕ No"

        if isinstance(value, (list, tuple, set)):
            return ", ".join(str(x) for x in value)

        if isinstance(value, dict):
            return ", ".join(
                f"{key}: {val}"
                for key, val in value.items()
            )

        return str(value)
    
    def _parse_node_info(self, node: TreeNode) -> dict:
        if not node:
            return {}
        if node.i_am != "file":
            return {}
        if not node.info:
            return {}
        fields = self._get_fields_on_db(node)
        if not fields:
            return {}
        return dict(zip(fields, node.info))
    
    def _set_statistics_node(self, node: TreeNode):
        if not self.set_statistics_callback:
            return
        else:
            self.set_statistics_callback(node)
        if not node:
            return
        
    
    def _format_db_file_property_value(self, name:str, value, node:TreeNode):
        if value is None:
            return None

        # ISO datetime fields
        if name.startswith("dt_"):
            try:
                value = datetime.fromisoformat(value).strftime(
                    "%Y-%m-%d %H:%M:%S.%f"
                )[:-3]
            except (TypeError, ValueError):
                # Keep the original value if it isn't a valid ISO date
                pass

        elif name == "size":
            value = self.fmap.fm.get_size_str_formatted(value)
        else:
            value = self._format_property_value(value)

        # Styling
        if name in ("id", "size"):
            value = f"[cyan]{value}[/]"

        elif name == "md5":
            value = f"[red]{value}[/]"

        elif name in ("filepath", "filename") and node.i_exist:
            if self.is_dark_theme():
                value = f"[bright_yellow]{value}[/]"
            else:
                value = f"[bright_blue]{value}[/]"
            
        elif name.startswith("dt_"):
            value = f"[magenta]{value}[/]"

        return value

    def _add_property(self, name, value):
        item = QtWidgets.QTreeWidgetItem(self.properties_tree, [name])
        label = QtWidgets.QLabel()
        label.setTextFormat(QtCore.Qt.TextFormat.RichText)
        label.setText(self.text_renderer.to_html(value))
        label.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        self.properties_tree.setItemWidget(item, 1, label)

    def _get_fields_on_db(self, node:TreeNode)->list[str]:
        if not node:
            return []
        if node.db and node.map:
            fm=self.fmap.cma.get_file_map(node.db)
            if fm:
                return fm.db.get_column_list_of_table(node.map)
        return []

# ==================================================================
# Table model
# ==================================================================

class RepeatedDuplicateTableModel(QtCore.QAbstractTableModel):
    """
    Lightweight model containing one row per group.

    It does NOT load the files belonging to the group.
    """

    COL_GROUP = 0
    COL_MD5 = 1
    COL_OCCURRENCES = 2
    COL_LOCATIONS = 3
    COL_SIZE = 4
    COL_POTENTIAL = 5

    HEADERS = [
        "Group",
        "MD5",
        "Occurrences",
        "Locations",
        "Size",
        "Potential Save",
    ]
    
    SortRole = QtCore.Qt.ItemDataRole.UserRole + 1

    def __init__(
        self,
        groups: dict,
        mode: str,
        tree_manager: TreeManager,
        parent=None
    ):
        super().__init__(parent)
        self.t_m =tree_manager
        self.fm=FileManipulate()
        self.groups = groups
        self.mode = mode
        self.dialog_parent=parent
        self.md5_list = list(groups.keys())

    # --------------------------------------------------------------
    # Required Qt model methods
    # --------------------------------------------------------------

    def rowCount(
        self,
        parent=QtCore.QModelIndex()
    ):
        if parent.isValid():
            return 0

        return len(self.md5_list)

    def columnCount(
        self,
        parent=QtCore.QModelIndex()
    ):
        if parent.isValid():
            return 0

        return len(self.HEADERS)

    def headerData(
        self,
        section,
        orientation,
        role=QtCore.Qt.ItemDataRole.DisplayRole
    ):

        if role != QtCore.Qt.ItemDataRole.DisplayRole:
            return None

        if orientation == QtCore.Qt.Orientation.Horizontal:
            return self.HEADERS[section]

        return str(section)

    def md5_for_row(self, row):
        if 0 <= row < len(self.md5_list):
            return self.md5_list[row]
        return None
    
    def row_for_md5(self, md5):
        try:
            return self.md5_list.index(md5)
        except ValueError:
            return None

    def data(self, index, role=QtCore.Qt.ItemDataRole.DisplayRole):

        if not index.isValid():
            return None

        row = index.row()
        column = index.column()
        md5 = self.md5_list[row]
        count = len(self.groups[md5])

        # --------------------------------------------------
        # Sorting values (raw values)
        # --------------------------------------------------

        if role == self.SortRole:
            if column == self.COL_GROUP:
                return row
            if column == self.COL_MD5:
                return md5
            if column == self.COL_OCCURRENCES:
                return count
            metadata = self.get_group_metadata(md5)
            if column == self.COL_LOCATIONS:
                return metadata["locations"]
            if column == self.COL_SIZE:
                return metadata["size"]
            if column == self.COL_POTENTIAL:
                return metadata["potential"]
            return None
        
        if role == QtCore.Qt.ItemDataRole.UserRole:
            md5 = self.md5_for_row(index.row())
            if md5:
                nodes = self.t_m.get_nodes_by_attribute("path", md5)
                if nodes and self.dialog_parent:
                    return self.dialog_parent.get_md5_node_state(nodes[0])

            return GroupState.NOT_LOADED

        # --------------------------------------------------
        # Display values
        # --------------------------------------------------

        if role == QtCore.Qt.ItemDataRole.DisplayRole:
            if column == self.COL_GROUP:
                return row
            if column == self.COL_MD5:
                return md5
            if column == self.COL_OCCURRENCES:
                return f"{count:,}"
            metadata = self.get_group_metadata(md5)
            if column == self.COL_LOCATIONS:
                return f"{metadata['locations']:,}"
            if column == self.COL_SIZE:
                return self._format_size(metadata["size"])
            if column == self.COL_POTENTIAL:
                return self._format_size(metadata["potential"])

        return None
    
    def _format_size(self, size):
        return self.fm.get_size_str_formatted(size or 0)
    
    def get_group_metadata(self, md5):

        node_list = self.t_m.get_nodes_by_attribute("path", md5)
        locations = set()
        size = 0
        selected_count = 0
        for md5_node in node_list:
            if md5_node.i_am != "md5":
                continue

            for child in md5_node.children:
                if child.i_am != "file":
                    continue
                if child.selected:
                    selected_count += 1
                locations.add(child.path)
                if child.size:
                    size = child.size

        count = len(self.groups[md5])

        return {
            "locations": len(locations),
            "size": size,
            "potential": max(0, count - selected_count) * size,
        }
    
    def refresh_group(self, md5):

        try:
            row = self.md5_list.index(md5)
        except ValueError:
            return

        self.dataChanged.emit(
            self.index(row, 0),
            self.index(row, len(self.HEADERS) - 1),
            [
                QtCore.Qt.ItemDataRole.DisplayRole,
                self.SortRole,
            ]
        )

    def refresh_all(self):

        if not self.md5_list:
            return

        self.dataChanged.emit(
            self.index(0, 0),
            self.index(len(self.md5_list) - 1, len(self.HEADERS) - 1),
            [
                QtCore.Qt.ItemDataRole.DisplayRole,
                self.SortRole,
            ]
        )
    

class GroupStateDelegate(QtWidgets.QStyledItemDelegate):

    def paint(self, painter, option, index):
        # Draw normal cell: background, selection and group number
        style_option = QtWidgets.QStyleOptionViewItem(option)
        self.initStyleOption(style_option, index)

        style = (
            option.widget.style()
            if option.widget
            else QtWidgets.QApplication.style()
        )

        painter.save()

        style.drawControl(
            QtWidgets.QStyle.ControlElement.CE_ItemViewItem,
            style_option,
            painter,
            option.widget
        )

        # Get state
        state = index.data(QtCore.Qt.ItemDataRole.UserRole)

        if isinstance(state, GroupState):
            icon = state.value
        else:
            icon = str(state) if state else ""

        # Draw icon on the right
        icon_rect = option.rect.adjusted(
            option.rect.width() - 30, 0, -5, 0
        )

        painter.setFont(QtGui.QFont("Segoe UI Emoji", 12))

        painter.drawText(
            icon_rect,
            QtCore.Qt.AlignmentFlag.AlignCenter,
            icon
        )

        painter.restore()

    def sizeHint(self, option, index):
        return QtCore.QSize(70, 28)
    
"""
Repeated / Duplicate Results Dialog
====================================

PURPOSE
-------
Presentation dialog for the results produced by:

    FileMapCliManager.find_repeated_duplicates_in_map()

The calculation/search is performed elsewhere by the Mapping dialog
and WorkerManager. This dialog does NOT perform the search.

The worker returns an index-like structure:

    {
        md5: [
            (db_map_pair_index, record_id),
            (db_map_pair_index, record_id),
            ...
        ],
        ...
    }

where db_map_pair_index refers to the corresponding entry in:

    db_map_pair_list = [
        (database, map/table),
        ...
    ]

The result therefore contains references to files in one or more
database/map pairs, rather than complete file information.

UI CONCEPT
----------
The dialog presents two complementary views:

    1. Results Table
    2. File Explorer Tree

The table shows ONE ROW PER GROUP and provides a compact overview
before loading individual files.

Example:

    Group | MD5        | Occurrences | Locations | Size | Potential Save
      0   | fb08c4...  | 38,723      | 12        | 555  | 20.5 MiB
      1   | fff64a...  | 30,002      |  2        | 555  | 16.5 MiB

Selecting a table row loads/displays that group's files in the
Explorer Tree.

IMPORTANT:
The table should remain lightweight. It should NOT construct all
TreeNodes or resolve every database record merely to display the
group list.

The Explorer Tree uses lazy loading. A group may contain tens of
thousands of occurrences, so individual database records must only
be resolved when required.

REPEATED VS DUPLICATE
---------------------
These are intentionally different concepts and therefore use
different tree structures.

REPEATED:
    Files with the same MD5 anywhere within the selected maps.

    Tree:

        MD5
        ├── file/path
        ├── file/path
        └── file/path

    The full path/location is important because files may exist in
    completely different folders, databases, or maps.

    Example:

        MD5: abc123... [47 occurrences]

        ├── C:\Projects\foo\.gitignore
        ├── C:\Projects\bar\.gitignore
        ├── C:\Projects\baz\.gitignore
        └── D:\Backup\foo\.gitignore

    Repeated does NOT mean redundant. For example, .gitignore files
    occurring in many repositories are expected and should normally
    not be removed automatically.

DUPLICATES:
    Files with the same MD5, in the SAME folder, but with different
    filenames.

    Tree:

        Folder
        ├── fileA
        ├── fileB
        └── fileC

    Example:

        C:\Downloads
        ├── invoice.pdf
        ├── invoice (1).pdf
        └── invoice (2).pdf

    The folder is therefore the natural grouping node for duplicates.

SINGLE TREE
-----------
Only ONE Explorer Tree is used.

The tree structure changes according to the current mode:

    Repeated:
        Group -> MD5 -> files

    Duplicate:
        Group -> Folder -> files

This avoids maintaining two synchronized trees.

SELECTION
---------
Selection represents files that are going to be REMOVED.

    [X] = selected for removal
    [ ] = kept

The selection state is independent from the tree presentation.

Internally, selection can be represented using the original result
references:

    (db_map_pair_index, record_id)

The tree is only a view of that selection state.

DEFAULT SELECTION
-----------------
Default selection is a policy, not part of the duplicate/repeated
calculation.

The calculation determines WHAT is repeated/duplicated.

The UI decides WHICH occurrences are initially selected for removal.

Examples:

    Keep oldest
    Keep newest
    Select all but oldest
    Select none
    Custom/default path rules

Defaults must be conservative for Repeated files because repetition
does not imply redundancy.

STATISTICS
----------
The dialog should show both group-level and selection-level
statistics.

Possible values:

    Groups
    Occurrences
    Selected files
    Selected size
    Potential save

Potential save for a group with N identical files of size S:

    (N - 1) * S

This is theoretical maximum space saving if one occurrence is kept.

The actual selected space is calculated from the current selection.

ARCHITECTURE
------------
Do NOT modify the existing calculation engine for this UI.

Keep the existing separation:

    Mapping Dialog
        |
        v
    WorkerManager
        |
        v
    find_repeated_duplicates_in_map()
        |
        v
    result dictionary
        |
        v
    RepeatedDuplicateResultDialog
        |
        +--> Results Table
        |
        +--> Explorer Tree
                  |
                  v
            Lazy DB Loader

The new lazy loader should be based on the existing DATABASE
lazy-loader implementation, because the result references database
records rather than ordinary filesystem objects.

There are currently three relevant tree/data models in the project:

    1. Standard model
       Reads files/folders directly from the local filesystem.

    2. Default/file-structure model
       Reads from dictionary-style file structure data.

    3. Database model
       Reads file/folder information directly from the FileMap
       database.

The new Repeated/Duplicate lazy loader should be derived/adapted
from the existing DATABASE lazy loader.

The main additional responsibility is resolving:

    (db_map_pair_index, record_id)

from the duplicate/repeated result into the appropriate database
record and presenting it as a TreeNode.

PERFORMANCE
-----------
Do NOT create TreeNodes for all occurrences when the dialog opens.

A result may contain groups such as:

    38,723 occurrences
    30,002 occurrences

The table should remain lightweight.

The tree should initially create only the group/root node and use
lazy loading for its children.

The MD5/result dictionary remains the source/index for the group;
the database lazy loader resolves individual occurrences when needed.

FUTURE
------
Potential future improvements:

    - configurable default-selection rules
    - path/name exclusion rules
    - sorting groups by occurrence count
    - sorting by potential space saving
    - group-level select/deselect
    - partial checkbox state for groups
    - export results
    - Create Selection Map using the existing selection-map system

TAKEOUT:
Calculation:
    "These files are related by MD5."

Selection policy:
    "These are the ones I think you should remove by default."

User:
    "This is what I actually want removed."

"""

from models.class_provider_engine import DefaultProviderEngine, FM
from models.class_action_provider import *

from models.class_style_provider import *
from models.class_lazy_loader import *
from controllers.class_database_manager import DatabaseInfo
from class_file_mapper import MapType

class RepeatedDuplicateSetter:
    """Sets the explorer configuration for the RepeatedDuplicate results dialog
    """
    def __init__(self, 
                 fmap:FileMapCliManager, 
                 db_map_pair_list:list,
                 modding_info:dict,
                 result:dict, # list of dicts md5 -> [(db_map_index, record_id), ...]
                 rep_dup_result_dbmap_pair:tuple[str]=None,
                 lazy_defaults:dict = None,
                 styles_dict:dict = None, # To include other styles later
                 parent =None
                 ):
        
        self.fmap = fmap
        self.modding_info = modding_info
        self.lazy_defaults = lazy_defaults
        self.styles_dict = styles_dict
        self.result_dbmap_pair=rep_dup_result_dbmap_pair or ("","")
        self.groups = result or {} # dict {md5: [(db_map_index, record_id), ...]}
        self.parent = parent
        self.config:ExplorerConfig = None
        self.dlg = None
        self.db_map_pair_list = db_map_pair_list

        self.group_md5_list = list(self.groups.keys())
        # map indexes for each db_map_pair
        self.map_dbmap_pairs={}
        for db_map_index, db_map_pair in enumerate(self.db_map_pair_list):
            self.map_dbmap_pairs[db_map_index]=db_map_pair

        # mode=modding_info.get("mode")
        # if mode == "repeated":        
        #     self._set_repeated_config()
        # else:
        #     self._set_duplicates_config()
        #     # raise AttributeError("Mode not supported!")
        
        self._set_repeated_config()

        if not isinstance(self.config,ExplorerConfig):
            return

        if not isinstance(self.config.explorer_style,TreeStyle):
                self.config.explorer_style = DefaultExplorerStyle() # text, tooltips, icons
        if not isinstance(self.config.tree_style,TreeStyleProvider):
            self.config.tree_style = DefaultTreeStyle() # role formatting by node, treemanager
        if not self.config.provider:
            self.config.provider =  DefaultProviderEngine()


    def _set_repeated_config(self):
        mode=self.modding_info.get("mode")
        if mode == "repeated":
            vname= f"{TEXT_ICONS['file']} Repeated" 
        else:
            vname=f"{TEXT_ICONS['document']} Duplicates"
        
        virtual_root = TreeNode(vname)
        virtual_root.loaded = True
        virtual_root.i_am = "root"

        if not self.group_md5_list:
            return        
        
        # self.map_dbmap_pairs
        for md5_idx,(md5,rep_list) in enumerate(self.groups.items()):
            # Load MD5 Node
            md5_node = TreeNode(f"{md5_idx} {md5}")
            md5_node.i_am = "md5"
            md5_node.mount = mode
            md5_node.path = md5
            md5_node.num_dirs=0
            md5_node.num_files = len(rep_list)
            md5_node.quantity = len(rep_list)
            md5_node.expand =False            
            md5_node.db = self.result_dbmap_pair[0]
            md5_node.i_exist = True
            md5_node.map = self.result_dbmap_pair[1]
            md5_node.info = rep_list
            md5_node.loaded = False
            virtual_root.add_child(md5_node)
                
        config = ExplorerConfig()
        # Basic
        config.root_node = virtual_root
        # 
        config.show_path_edit = False
        config.show_context_menu = True
        # Mode selection
        config.selection_by_type_mode = SelectionByTypeMode.FILES_ONLY
        config.checkbox_mode = CheckBoxMode.CHECKBOX
        config.selection_mode = SelectionMode.MULTI
        config.visibility_mode = VisibilityMode.VISIBLE
        # You must pass lazy_loader, providers and styles in agreement to Mode selection
        lazy_class = RepeatedLazyLoader()
        lazy_class.set_filemap(self.fmap)
        lazy_class.set_db_map_pair_list(self.db_map_pair_list)
        # initial settings
        lazy_defaults=self.lazy_defaults 
        if not isinstance(lazy_defaults,dict):
            lazy_defaults = {}
        lazy_class.set_defaults(lazy_defaults.get("defaults",[]))
        lazy_class.set_hidden(lazy_defaults.get("hidden",[]))
        lazy_class.set_blank(lazy_defaults.get("blank",[]))
        lazy_class.set_locked(lazy_defaults.get("locked",[]))
        lazy_class.set_filtered(lazy_defaults.get("filtered",[]))

        config.lazy_loader = lazy_class
        config.provider = DefaultProviderEngine() # functions for behavior
        config.action_provider = RepDupActionProvider() #DefaultFileActionProvider() # menu, shortcuts, global shortcuts
        styles_dict=self.styles_dict
        if not isinstance(styles_dict,dict):
            styles_dict={}
        config.explorer_style = styles_dict.get("explorer_style",DefaultExplorerStyle()) # text, tooltips, icons
        config.tree_style = styles_dict.get("tree_style",DefaultTreeStyle()) # role formatting by node, treemanager
        
        config.extra_columns=[
            TreeColumn(
                key="type",
                title="Type",
                value=lambda node: node.i_am,
            ),
            TreeColumn(
                key="path",
                title="Location",
                value=lambda node: node.itempath, #getattr(node, "path", ""),
            ),
        ]

        self.config = config

    
        
