# compare_dialog.py
from PyQt6 import QtCore, QtGui, QtWidgets
from widgets.class_qt_map_progress import QtMapProgress

from collections import deque
import threading
from datetime import datetime

from controllers.class_filemap_cli_manager import FileMapCliManager
from controllers.mapping_worker_thread import WorkerManager
from functional.class_icons import Icons
from functional.class_text_renderer import TextRenderer
from functional.class_text_exporter import ExporterHandler, TableTextExporter
from widgets.class_explorer_tree_widget import *
from widgets.search_query_widget import *
from widgets.ask_new_name_dialog import NewMapDialog

from models.class_provider_engine import DefaultProviderEngine, FM
from models.class_action_provider import *
from models.class_filter_provider import *

from models.class_style_provider import *
from models.class_lazy_loader import *
from controllers.class_database_manager import DatabaseInfo
from class_file_mapper import MapType

from functional.class_LogHandler import LM
log=LM.get_logger_with_handler("SearchDialog","debug",True,None)

from copy import deepcopy
from dataclasses import dataclass

@dataclass
class SearchResult:
    idx: int
    user_query: str
    sql_where: str
    temp_map: str
    temp_db: str
    temp_db_map_pair: tuple[str,str]
    origin_db: str
    origin_map: str
    origin_db_map_pair: tuple[str,str]
    idx_dict: dict
    matches: int = 0
    title: str = ""

NODE_HIDDEN_PROPERTIES = {
    "parent",
    "children",
}


class SearchDialogSetter:
    """Sets the configuration for the search dialog
    """
    def __init__(self, 
                 fmap:FileMapCliManager, 
                 db_map_pair_list:list,
                 worker_manager: WorkerManager,
                 modding_info:dict,
                 lazy_defaults:dict = None,
                 styles_dict:dict = None, # To include other styles later
                 parent =None
                 ):
        
        self.fmap = fmap
        self.worker_manager = worker_manager
        self.modding_info = modding_info
        self.lazy_defaults = lazy_defaults
        self.styles_dict = styles_dict
        self.parent = parent
        self.config = None
        self.dlg = None
        self.db_map_pair_list =db_map_pair_list

        # mode=modding_info.get("mode")
        # if mode == "Search":        
        #     self._set_db_mode_config()
        self._set_db_mode_config()
            
            # raise AttributeError("Mode not supported!")
        if not isinstance(self.config,ExplorerConfig):
            return
        
        if not isinstance(self.config.explorer_style,TreeStyle):
                self.config.explorer_style = DefaultExplorerStyle() # text, tooltips, icons
        if not isinstance(self.config.tree_style,TreeStyleProvider):
            self.config.tree_style = DefaultTreeStyle() # role formatting by node, treemanager

        self.dlg = SearchDialog(fmap=self.fmap,
                                db_map_pairs=self.db_map_pair_list,
                                worker_manager=self.worker_manager,
                                modding_info=self.modding_info,
                                explorer_config=self.config,
                                parent=self.parent,
                                )
        
    def _get_selected_dbs(self)->list[DatabaseInfo]:
        db_info_list = self.fmap.get_active_databases_in_dbm()
        db_list = []
        selected_db_info_list=[]
        for (a_db,_) in self.db_map_pair_list:
            if a_db not in db_list:
                db_list.append(a_db)
        for db in db_info_list:
            if not db.active:
                continue
            if str(db.database_filepath) not in db_list:
                continue
            selected_db_info_list.append(db)
        return selected_db_info_list
    
    def _get_selected_maps_from_db_pair(self,db:DatabaseInfo):
        selected_maps=[]
        for (a_db,a_map) in self.db_map_pair_list:
            maps_in_db=self.fmap.get_maps_in_db(a_db)
            if (a_db == str(db.database_filepath) 
                and a_map in maps_in_db):
                selected_maps.append(a_map)
        return selected_maps

    def _set_db_mode_config(self):
        virtual_root = TreeNode("Map Explorer")
        virtual_root.loaded = True
        virtual_root.i_am = "root"

        db_info_list = self._get_selected_dbs()

        for idx, db in enumerate(db_info_list):
            maps_list = self._get_selected_maps_from_db_pair(db)
            if not maps_list:
                continue
            # Load databases
            db_node = TreeNode(f"{idx} {db.name}")
            db_node.i_am = "database"
            db_filepath=str(db.database_filepath)
            db_node.path = "" # do not add to path
            db_node.db = db_filepath
            db_node.i_exist = db.active
            db_node.map = None
            db_node.info = db_filepath
            db_node.loaded = True
            virtual_root.add_child(db_node)
            # Load maps
            for a_map in maps_list:
                mount,serial = self.fmap.get_mount_serial_of_map(db_filepath,a_map) 
                map_node = TreeNode(f"{a_map} @ ({mount})")
                map_node.i_am = "map"
                # map_full_path = self.fmap.get_full_mount_path_of_map(db_filepath,a_map) 
                map_node.path = mount
                map_node.info = (db_filepath,a_map)
                map_node.loaded = False
                map_node.db = db_filepath
                map_node.i_exist=self.fmap.is_mount_serial_active(mount,serial)
                map_node.map = a_map
                db_node.add_child(map_node)
                # Children are added with results
                #self._add_db_map_children(map_node,map_node.path,map_full_path)
                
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
        lazy_class = DatabaseLazyLoader()
        lazy_class.set_filemap(self.fmap)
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
        config.action_provider = SearchFileActionProvider() # menu, shortcuts, global shortcuts
        styles_dict=self.styles_dict
        if not isinstance(styles_dict,dict):
            styles_dict={}
        config.explorer_style = styles_dict.get("explorer_style",DefaultExplorerStyle()) # text, tooltips, icons
        config.tree_style = styles_dict.get("tree_style",DefaultTreeStyle()) # role formatting by node, treemanager
        self.config = config

    def get_dialog(self):
        return self.dlg
        
##########################################################################
##########################################################################

class SearchDialog(QtWidgets.QDialog):

    refresh_mapping_tree = QtCore.pyqtSignal()
    mapping_is_running_signal = QtCore.pyqtSignal()
    mapping_is_not_running_signal = QtCore.pyqtSignal()
    dialog_exit = QtCore.pyqtSignal(str)

    def __init__(self, 
                 fmap: FileMapCliManager ,
                 db_map_pairs: list,
                 explorer_config:ExplorerConfig,
                 worker_manager:WorkerManager,
                 modding_info=None, 
                 parent=None):
        super().__init__(parent)
        self.fmap = fmap
        self.db_map_pairs = db_map_pairs
        self.modding_info = modding_info
        self.worker_manager = worker_manager
        self.explorer_config = explorer_config
        self.icons=Icons()
        self.text_renderer = TextRenderer()

        self.s_result = None # list[SearchResult]        
        self._has_been_searched=False
        self._explorer_root_node=None
        self.debug_counter=0
        self._lazy_loading = False
        self.statistic_dict={}
        
        self.db_idx_map_registry=[]

        self.setWindowTitle("Search")
        self.setWindowIcon(self.icons.icon("search"))
        self.resize(1600, 950)

        self.build_ui()
        self.results_tree.show_filter_widget(self.is_filter_showing)

    def build_ui(self):

        # ==============================================================
        # Query widget
        # ==============================================================

        self.search_widget = SearchQueryWidget(self.fmap,parent=self)
        self.search_widget.searchRequested.connect(self._on_search_requested)
        self.search_widget.queryCleared.connect(self._clear_search)

        # ==============================================================
        # View filters
        # ==============================================================

        filter_group = QtWidgets.QGroupBox("🛠️ Tools and Filters")

        filter_layout = QtWidgets.QHBoxLayout(filter_group)

        self.toggle_filters = QtWidgets.QToolButton()
        self.toggle_filters.setIcon(self.icons.icon("filtersolid","blue"))
        self.toggle_filters.setAutoRaise(True)
        self.toggle_filters.setEnabled(True)
        self.toggle_filters.setFixedWidth(32)
        self.toggle_filters.setToolTip("Enable/disable Filters")
        self.toggle_filters.clicked.connect(self.apply_filters)

        self.clear_search_icon = QtWidgets.QToolButton()
        self.clear_search_icon.setIcon(self.icons.icon("clear"))
        self.clear_search_icon.setAutoRaise(True)
        self.clear_search_icon.setEnabled(True)
        self.clear_search_icon.setFixedWidth(32)
        self.clear_search_icon.setToolTip("Clear Search")
        self.clear_search_icon.clicked.connect(self.search_widget.clear_search)

        self.show_files_cb = QtWidgets.QCheckBox("Files")
        self.show_files_cb.setChecked(True)

        self.show_folders_cb = QtWidgets.QCheckBox("Folders")
        self.show_folders_cb.setChecked(True)

        self.show_size_cb = QtWidgets.QCheckBox("Show Size")
        self.show_size_cb.setChecked(True)

        self.show_dates_cb = QtWidgets.QCheckBox("Show Dates")
        self.show_dates_cb.setChecked(False)

        self.show_md5_cb = QtWidgets.QCheckBox("Show MD5")
        self.show_md5_cb.setChecked(False)

        filter_layout.addWidget(self.toggle_filters)
        filter_layout.addWidget(self.clear_search_icon)
        # filter_layout.addWidget(self.show_files_cb)
        # filter_layout.addWidget(self.show_folders_cb)
        # filter_layout.addWidget(self.show_size_cb)
        # filter_layout.addWidget(self.show_dates_cb)
        # filter_layout.addWidget(self.show_md5_cb)

        # Keep filters on the left rather than stretching them
        filter_layout.addStretch(1)

        # ==============================================================
        # Results area
        # ==============================================================

        results_splitter = QtWidgets.QSplitter(
            QtCore.Qt.Orientation.Horizontal
        )

        ##################################
        # Explorer widget
        ##################################
        self.results_tree = ExplorerTreeWidget(self.explorer_config)
        self.results_tree.userSelectionChanged.connect(self.on_selection_changed)
        # self.results_tree.actionEvaluated.connect(self.on_action_evaluated)
        self.results_tree.exportRequested.connect(self.on_export_requested)
        self.results_tree.exportFormatChanged.connect(self.on_export_format_changed)
        self.results_tree.lazyLoading.connect(self.on_lazy_loading)
        #self.results_tree.nodeDoubleClicked.connect(self._show_node_properties)
        self.results_tree.nodeClicked.connect(self._show_node_properties)
        self.results_tree.currentSelectionChanged.connect(self._on_current_selection_changed)
        self.results_tree.filtersApplied.connect(self.filters_applied)
        if isinstance(self.explorer_config.filter_provider,DefaultFilterProvider):
            self.explorer_config.filter_provider.set_filemap(self.fmap)
        # Exporter widget
        self._set_export_default_configuration()

        self.properties_tree = QtWidgets.QTreeWidget()
        self.properties_tree.setHeaderLabels(
            ["Property", "Value"]
        )

        results_splitter.addWidget(self.results_tree)
        results_splitter.addWidget(self.properties_tree)

        results_splitter.setSizes([1200, 400])

        # ==============================================================
        # Statistics
        # ==============================================================

        stats_group = QtWidgets.QGroupBox("Statistics")

        stats_layout = QtWidgets.QHBoxLayout(stats_group)

        self.files_label = QtWidgets.QLabel("Node Files: 0")
        self.folders_label = QtWidgets.QLabel("Node Folders: 0")
        self.quantity_label = QtWidgets.QLabel("Node Quantity: 0")
        self.size_label = QtWidgets.QLabel("Size: 0 MB")
        self.db_matches_label = QtWidgets.QLabel("DB Matches: 0")
        self.map_matches_label = QtWidgets.QLabel("Map Matches: 0")
        self.selected_label = QtWidgets.QLabel("Selected: 0")

        stats_layout.addWidget(self.quantity_label)
        stats_layout.addSpacing(20)

        stats_layout.addWidget(self.files_label)
        stats_layout.addSpacing(20)

        stats_layout.addWidget(self.folders_label)
        stats_layout.addSpacing(20)

        stats_layout.addWidget(self.size_label)
        stats_layout.addSpacing(33)

        stats_layout.addWidget(self.db_matches_label)
        stats_layout.addSpacing(20)

        stats_layout.addWidget(self.map_matches_label)
        stats_layout.addSpacing(20)

        stats_layout.addWidget(self.selected_label)

        stats_layout.addStretch(1)

        # ==============================================================
        # Action buttons
        # ==============================================================

        button_layout = QtWidgets.QHBoxLayout()

        self.selection_map_button = QtWidgets.QPushButton("Create Selection Map")
        self.selection_map_button.setIcon(self.icons.icon("selection map"))
        self.selection_map_button.clicked.connect(self._create_selection_map)

        self.filter_button = QtWidgets.QPushButton("Filter Tree")
        self.filter_button.setIcon(self.icons.icon("eye solid","#1c71d8"))
        self.is_filter_showing = False
        self.filter_button.clicked.connect(self._toggle_filter_show)

        self.export_button = QtWidgets.QPushButton("Export")
        self.export_button.setIcon(self.icons.icon("export"))
        self.is_export_showing = False
        self.export_button.clicked.connect(self._toggle_export_show)

        # self.delete_button = QtWidgets.QPushButton("Delete")

        # self.copy_button = QtWidgets.QPushButton("Copy Results")

        self.close_button = QtWidgets.QPushButton("Close")

        button_layout.addWidget(self.selection_map_button)
        button_layout.addWidget(self.export_button)
        button_layout.addWidget(self.filter_button)
        # button_layout.addWidget(self.delete_button)
        # button_layout.addWidget(self.copy_button)
        button_layout.addStretch(1)
        button_layout.addWidget(self.close_button)

        # ==============================================================
        # Main layout
        # ==============================================================

        main_layout = QtWidgets.QVBoxLayout(self)

        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(8)

        # Query widget gets the most natural amount of space
        main_layout.addWidget(self.search_widget)
        main_layout.addWidget(filter_group)

        # Results should consume all remaining vertical space
        main_layout.addWidget(results_splitter,1)
        main_layout.addWidget(stats_group)
        main_layout.addLayout(button_layout)

        # ==============================================================
        # Final sizing
        # ==============================================================

        self.results_tree.tree.setAlternatingRowColors(True)
        self.results_tree.tree.setUniformRowHeights(False)

        self.properties_tree.setAlternatingRowColors(True)

        self.close_button.clicked.connect(self.reject)

    def log_callback(self,*args):
        self.log_print(*args, logger=log, level="info", sep=" ", end="")
    
    @staticmethod
    def log_print(*args, logger=None, level="info", sep=" ", end="\n"):
        text = sep.join(str(arg) for arg in args) + end
        log_func = getattr(logger, level) if logger else getattr(logging, level)
        log_func("%s", text)

    def _on_search_requested(self,user_query_txt, sql_where):
        #set this to a worker
        self.search_for_(user_query_txt, sql_where)
    
    def _set_export_default_configuration(self):
        ex_cfg=self.fmap.cfg.export
        selection=ex_cfg.get("default_selection","file_tree") # options: "expanded", "selected", "file_tree","directory_tree"
        format=ex_cfg.get("default_format", "filestruct_json") #options: "filestruct_json", "list_txt", "list_csv", "text_tree"
        selected_fields=ex_cfg.get("default_selected_fields") # null -> all selected [] -> none selected
        ex_wid=self.results_tree.export_widget
        ex_wid.setSelection(selection)
        ex_wid.setFormat(format)
        field_list=ex_wid.getFields()
        field_id_list=[]
        if isinstance(selected_fields,list):
            for an_id,a_field in field_list:
                if a_field in selected_fields:
                    field_id_list.append(an_id)
            ex_wid.setSelectedFields(field_id_list)
    
    def search_for_(self, user_query_txt, sql_where):

        (temp_db, idx_map)=self.fmap.do_a_search(self.db_map_pairs,
                              sql_where,
                              log_callback=self.log_callback, # set log_callback
                              )
        self.s_result=[]
        for idx,idx_dict in idx_map.items():
            s_result=self._get_search_result_obj(idx, temp_db, idx_dict , user_query_txt, sql_where)
            self.s_result.append(s_result)

        self.db_idx_map_registry.append((temp_db, idx_map , user_query_txt, sql_where))
        # do this with Qtimer oneshot
        self._do_statistic()
        self._load_search_results_to_tree()
    
    def _do_statistic(self):
        self.statistic_dict={}        
        tot_total=0
        for s_r in self.s_result:
            if isinstance(s_r,SearchResult):
                total=self.statistic_dict.get(f"Total_{s_r.temp_db}",0)
                self.statistic_dict.update({s_r.temp_db_map_pair:s_r.matches})
                total+=s_r.matches
                self.statistic_dict.update({f"Total_{s_r.temp_db}":total})
                tot_total+=s_r.matches
        self.statistic_dict.update({f"Total":tot_total})

    
    def _get_search_result_obj(self,idx, temp_db, idx_dict , user_query_txt, sql_where)->SearchResult:
        self.log_callback(f"{idx} Search '{user_query_txt}' found {idx_dict['matches']} matches!")
        return SearchResult(idx = idx,
                            user_query = user_query_txt,
                            sql_where = sql_where,
                            idx_dict=idx_dict,
                            temp_map = idx_dict["name"],
                            temp_db = temp_db,
                            temp_db_map_pair = (temp_db, idx_dict["name"]),
                            origin_db = idx_dict["db_map_pair"][0],
                            origin_map = idx_dict["db_map_pair"][1],
                            origin_db_map_pair = idx_dict["db_map_pair"],
                            matches = idx_dict["matches"],
                            )
    


    def _get_db_info_obj(self,db_filepath:str)->DatabaseInfo:
        db_info_list = self.fmap.get_active_databases_in_dbm()
        for db in db_info_list:
            if not db.active:
                continue
            if str(db.database_filepath) == db_filepath:
                return db    
        return None
    
    def _clear_search(self):
        if not self._has_been_searched:
            return
        # get tree manager 
        model=self.results_tree.model
        t_m=self.results_tree.model.t_m
        root_node = t_m.root
        self.results_tree.set_title_label_text("Map Explorer")
        self._has_been_searched = False
        # remove all children
        try:
            model.beginResetModel()
            for ch_node in root_node.children[:]:
                t_m.remove_node(ch_node)
            
            for e_node in self._explorer_root_node.children:
                e_copy=deepcopy(e_node)
                # print("E_NODE AFTER DEEP:", type(e_copy), e_copy)
                t_m.add_child(root_node,e_copy)   
        finally:
            model.endResetModel() 
        self._explorer_root_node = None

    def _load_search_results_to_tree(self):
        if not self.s_result:
            return
        # get tree manager 
        model=self.results_tree.model
        t_m=self.results_tree.model.t_m
        root_node = t_m.root
        root_node.expand = True
        #print("ROOT:", type(root_node), root_node)
        if not self._has_been_searched:
            self._explorer_root_node = deepcopy(root_node)
            #print("ROOT AFTER DEEP:", type(root_node), root_node)
            self._has_been_searched = True
        self.results_tree.set_title_label_text(f"Search Results: {self.statistic_dict.get('Total')} matches!")
        # remove all children
        model.beginResetModel()
        try:
            for ch_node in root_node.children[:]:
                t_m.remove_node(ch_node)
            
            for s_r in self.s_result:
                if not isinstance(s_r,SearchResult):
                    continue
                self._load_a_search_result_to_tree(root_node=root_node, s_r=s_r)
        finally:
            model.endResetModel()

    def _load_a_search_result_to_tree(self,root_node:TreeNode,s_r:SearchResult):
        #print("1 _load_a_search_result_to_tree entered")
        is_on_db = False
        total_matches=self.statistic_dict.get(f"Total_{s_r.temp_db}",0)
        if len(root_node.children)>0:
            for chdb_node in root_node.children:
                if chdb_node.i_am == "database" and chdb_node.db == s_r.temp_db:
                    is_on_db=True
                    db_node=chdb_node
                    db_node.expand = True
                    break
        #print(f"2 is_on_db={is_on_db}")
        if not is_on_db:
            # Load database
            db=self._get_db_info_obj(s_r.origin_db)
            db_node = TreeNode(f"Search Result {db.name} - {total_matches} matches found!")
            db_node.i_am = "database"
            real_db_filepath=str(db.database_filepath)
            db_node.path = "" # do not add to path
            db_node.db = real_db_filepath
            db_node.i_exist = db.active
            db_node.map = None
            db_node.info = s_r.temp_db
            db_node.loaded = True
            db_node.expand = True
            #print(f"3 dbnode formed={db_node}")
            root_node.add_child(db_node)
        #print(f"4 db_node={db_node}")
        # Load map                    
        mount,serial = self.fmap.get_mount_serial_of_map(s_r.temp_db,s_r.temp_map) 
        map_node = TreeNode(f"{s_r.temp_map} @ ({mount}) - found {s_r.matches} matches!")
        map_node.i_am = "map"
        map_node.path = mount
        map_node.info = s_r.temp_db_map_pair+s_r.origin_db_map_pair # add the pair so tup len = 4
        map_node.loaded = False
        map_node.db = s_r.temp_db
        map_node.i_exist=self.fmap.is_mount_serial_active(mount,serial)
        map_node.mount = mount
        map_node.serial = serial
        map_node.map = s_r.temp_map
        map_node.expand = True
        #print(f"5 map_node formed={map_node}")
        db_node.add_child(map_node)
        # Children are added with results
        map_full_path = self.fmap.get_full_mount_path_of_map(s_r.temp_db,s_r.temp_map) 
        self._add_db_map_children(map_node,map_full_path)
        # Set by the lazyloader
        #  # database mapping
        # map_node.db_id = None
        # # file mapping
        # map_node.itempath = None
        # map_node.quantity = 0
        # map_node.num_files = None
        # map_node.num_dirs = None

    def _add_db_map_children(self,map_node:TreeNode,full_path):    
        multiple_folders=self.modding_info.get("multiple_folders")
        # Single folder level
        p_node=map_node
        #print(f"6 adding children={map_node}")
        if not multiple_folders:
            ch_path=self.fmap.fm.remove_mount_from_path(p_node.mount,full_path,remove_start_separator=True)
            p_node.loaded=True
            ch_node=TreeNode(ch_path)
            ch_node.i_am ="dir"
            ch_node.db = p_node.db
            ch_node.map = p_node.map
            ch_node.mount = p_node.mount
            ch_node.serial = p_node.serial
            ch_node.itempath = self._normalize_itempath(ch_path)
            ch_node.path = full_path
            ch_node.i_exist = os.path.exists(full_path)
            ch_node.loaded=False
            ch_node.locked=True
            p_node.add_child(ch_node)
            #print(f"7 child added={ch_node} to {p_node}")
            return
        
        # Multiple folder levels loading
        path_list=self.fmap.fm.path_to_list(full_path)
        if p_node.mount not in ["/","\\",os.sep]:
            # Remove the mount is included on map_node.path
            path_list=path_list[1:]
        for iii,a_dir in enumerate(path_list):
            p_node.loaded=True
            ch_node=TreeNode(a_dir)
            ch_node.i_am ="dir"
            ch_node.db = p_node.db
            ch_node.map = p_node.map
            ch_node.mount = p_node.mount
            ch_node.serial = p_node.serial
            ch_node.path = os.path.join(p_node.path,a_dir)
            ch_path=self.fmap.fm.remove_mount_from_path(p_node.mount,full_path,remove_start_separator=True)
            ch_node.itempath = self._normalize_itempath(ch_path)
            ch_node.i_exist = os.path.exists(ch_node.path)

            ch_node.loaded=False
            ch_node.locked=True
            # Dont expand the last path else it loads the first files and folders for all maps
            if iii<len(path_list)-1:
                ch_node.expand=True
            p_node.add_child(ch_node)
            # Next iteration
            p_node = ch_node
    
    def _normalize_itempath(self,path):
        if not path:
            return path
        if len(path)==1 and path in ["/", "\\", os.sep]:
            return path
        if path[0] in ["/", "\\", os.sep]:
            #remove / in beguining
            path=path[1:]
        if path[-1] not in ["/", "\\", os.sep]:
            return path + os.sep #add / in the end
        else:
            return path
    
    def on_lazy_loading(self, is_loading: bool):
        """Change the mouse cursor while lazy loading is active."""
        if is_loading:
            if not self._lazy_loading:
                self._lazy_loading = True
                QtWidgets.QApplication.setOverrideCursor(
                    QtCore.Qt.CursorShape.WaitCursor
                )
        else:
            if self._lazy_loading:
                self._lazy_loading = False
                QtWidgets.QApplication.restoreOverrideCursor()   
                self._set_statistics_node(self.results_tree.current_node())
    
    def _on_current_selection_changed(self,current_selection_list:list):
        if current_selection_list and isinstance(current_selection_list,list): 
            self._set_statistics_node(current_selection_list[0])

    def apply_filters(self):
        if self.results_tree.filter_widget:
            self.results_tree.filter_widget.external_toggle_apply_filters()
    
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
        self.results_tree.show_filter_widget(self.is_filter_showing)

    def _toggle_export_show(self):
        if self.is_export_showing:
            self.export_button.setIcon(self.icons.icon("export"))
            self.is_export_showing = False
        else:
            self.export_button.setIcon(self.icons.icon("notexport"))
            self.is_export_showing = True
        self.results_tree.show_export_widget(self.is_export_showing)
    
    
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

    def is_dark_theme(self):
        color = self.palette().color(QtGui.QPalette.ColorRole.Window)
        return color.lightness() < 128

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
    
    def _set_statistics_node(self, node: TreeNode):
        if not node:
            return
        db_total_matches=self.statistic_dict.get(f"Total_{node.db}",0)
        map_total_matches=self.statistic_dict.get((node.db,node.map),0)
        # sel_node_list=self.results_tree.selected_nodes()
        all_selected=len(self.results_tree.selected_ids())

        self.files_label.setText(f"Node Files: {node.num_files or 0}")
        self.folders_label.setText(f"Node Folders: {node.num_dirs or 0}")
        self.quantity_label.setText(f"Node Quantity: {node.quantity or 0}")
        if node.size:
            value = self.fmap.fm.get_size_str_formatted(node.size)
        else:
            value = 0
        self.size_label.setText(f"Size: {value}")
        self.db_matches_label.setText(f"DB Matches: {db_total_matches}")
        self.map_matches_label.setText(f"Map Matches: {map_total_matches}")
        self.selected_label.setText(f"Selected: {all_selected}")

    def on_selection_changed(self,nodes_list):
        if isinstance(nodes_list,list) and len(nodes_list)>0:
            node=nodes_list[0]
            if isinstance(node,TreeNode):
                self._set_statistics_node(node)
    
    def on_export_requested(self,export_dict: dict):
        self.log_callback("Got export Request " + 
            "\n".join([f"{kkk}: {vvv} " for kkk,vvv in export_dict.items()]))
        t_m=self.results_tree.model.t_m
        ex_handler=ExporterHandler(fmap=self.fmap,
                        export_request_dict=export_dict,
                        root_node=t_m.root,
                        style=DefaultExportStyle(), 
                        available_fields=None,
                        available_formats=None,
                        log_callback=self.log_callback,
                        )
        was_exported, msg = ex_handler.do_export()
        msgbox=MsgBoxHelper()
        filepath_target=export_dict.get("target")
        if was_exported:
            msgbox.show("Export",
                    f"File {filepath_target} was Successfully Exported!",
                    icon=QMessageBox.Icon.Information,
                    buttons=None,
                    default=None,
                    detailed_text=msg,
                    informative_text=None,
                    )
        else:
            msgbox.show("Export",
                    f"File {filepath_target} was Not Exported!",
                    icon=QMessageBox.Icon.Critical,
                    buttons=None,
                    default=None,
                    detailed_text=msg,
                    informative_text=None,
                    )
    
    def on_export_format_changed(self,format_tup):
        label,format = format_tup
        ex_wid=self.results_tree.export_widget
        if format not in ("filestruct_json", "list_txt", "list_csv", "text_tree"):
            return
        if format == "filestruct_json":
            req_fields=['filename','filepath','id','size']
        elif format == "list_txt":
            req_fields=['id']
        elif format == "list_csv":
            req_fields=['id']
        elif format == "text_tree":
            req_fields=['filename','filepath']
        ex_wid.SetRequiredFields(req_fields)
    
    def _create_selection_map(self):

        selected_nodes_list=self.results_tree.selected_nodes()
        msgbox = MsgBoxHelper()
        if not selected_nodes_list:
            
            msgbox.show("Create Selection Map",
                    "There are no selected items to Create a Map!\n Select some Files first :P",
                    icon=QMessageBox.Icon.Critical,
                    buttons=None,
                    default=None,
                    detailed_text=None,
                    informative_text=None,
                    )
            return    
        mount_serial_list,mount_serial_dict=self._get_mount_serial_pair(selected_nodes_list)
        if len(mount_serial_list)<1:
            log.debug("_create_selection_map No mount serial")
            return
        maps_created=[]
        for mount_serial_pair in mount_serial_list:
            mount,serial =mount_serial_pair
            dialog = NewMapDialog(fmap = self.fmap, 
                                default_map_name = None, 
                                title = f"Create Selection Map for ({mount},{serial})", 
                                icon_name = "selection map", 
                                parent = self)

            if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
                log.debug("_create_selection_map User did not accept")
                continue
            db_to, map_to = dialog.get_values()
            common_path=self._get_common_path(mount_serial_pair,mount_serial_dict)
            fm=self.fmap.cma.get_file_map(db_to)
            if not fm:
                log.debug("_create_selection_map No file mapper")
                continue
            # route database logger
            fm.db.set_log_callback(self.log_callback)
            # Destination table fields
            origin_db, origin_map = self._get_origin_from_nodes(mount_serial_pair, mount_serial_dict)
            origin_fm=self.fmap.cma.get_file_map(origin_db)
            if not origin_fm:
                log.debug(f"_create_selection_map No Origin Filemapper: {origin_db}")
                continue
            field_list = origin_fm.db.get_column_list_of_table(origin_map)
            if not field_list:
                log.debug("_create_selection_map No fieldlist")
                continue
            origin_info=self.fmap.cma.get_map_info_as_dict(origin_db, origin_map)
            mappath=self.fmap.fm.remove_mount_from_path(
                origin_info['mount'], common_path,remove_start_separator=True)
            
            # Get data selected nodes
            data = self._get_data_from_nodes(
                mount_serial_pair, mount_serial_dict, field_list)
            if not data:
                log.debug("_create_selection_map No data")
                continue

            #Create Selection map 
            fm.db.create_connection()
            was_indexed=fm.add_table_to_mapper_index(map_to, mappath, 
                MapType.SELECTION.value)
            if not was_indexed:
                log.debug("_create_selection_map Not indexed")
                continue
            # fix mount and serial
            was_mount_serial_set=fm.set_mount_serial_to_map(
                    map_to, origin_info['mount'],origin_info['serial'])
            if not was_mount_serial_set:
                log.debug(f"_create_selection_map mount and serial failed")
                continue
            fm._create_map_in_db(map_to)
            an_id=fm.get_table_id(map_to)
            if an_id:
                was_inserted = fm.db.insert_data_to_table(map_to,data)
                if not was_inserted:
                    log.debug("_create_selection_map No data inserted")
                    continue
                if db_to != origin_db:
                    fm.set_origin_db_map(map_to,origin_db,origin_map)
                else:
                    # dont set origin_db if is the same database
                    fm.set_origin_db_map(map_to,origin_map=origin_map)
                # test = fm.db.get_data_from_table(map_to,'*')
                maps_created.append((db_to,map_to))
            else:
                log.debug("_create_selection_map No id")
        
        if maps_created:
            #Set the correct size of new map in cache
            self.fmap.refresh_map_size_cache()
            # Ask for refresh
            self.refresh_mapping_tree.emit()

            dmsg="Maps Created:"
            for iii,db_map_pair in enumerate(maps_created):
                dmsg+="\n"+"-"*33
                dmsg+=f"\n{iii}\tDatabase: {db_map_pair[0]}"
                dmsg+=f"\n{iii}\t     Map: {db_map_pair[1]}"
            dmsg+="\n"+"-"*33
            msgbox.show("Create Selection Map",
                    f"Successfully created {len(maps_created)} selection maps!",
                    icon=QMessageBox.Icon.Information,
                    buttons=None,
                    default=None,
                    detailed_text=dmsg,
                    informative_text=None,
                    )
    
   
    def _get_mount_serial_pair(self,selected_nodes_list:list[TreeNode])->list[tuple]:
        mount_serial_pair_list=[]
        mount_serial_pair_node_dict={}
        for node in selected_nodes_list:
            mount_serial_pair = (node.mount, node.serial)
            if mount_serial_pair not in mount_serial_pair_list:
                mount_serial_pair_list.append(mount_serial_pair)
            ms_p_l=mount_serial_pair_node_dict.get(mount_serial_pair,[])
            ms_p_l+=[node]
            mount_serial_pair_node_dict.update({mount_serial_pair:ms_p_l})
        return mount_serial_pair_list, mount_serial_pair_node_dict
    
    def _get_common_path(self,mount_serial_pair, mount_serial_dict:dict)->str:
        node_list=mount_serial_dict.get(mount_serial_pair,[])
        paths_list=[]
        for node in node_list:
            if isinstance(node,TreeNode):
                paths_list.append(node.path)
        if paths_list:
            return self.fmap.fm.get_common_path(paths_list)
        return ""
    
    def _get_data_from_nodes(self, mount_serial_pair, mount_serial_dict: dict, fields:list):
        """
        Build database rows from the selected TreeNodes belonging to
        one (mount, serial) pair.

        The returned rows follow the supplied database field order.
        """
        node_list = mount_serial_dict.get(mount_serial_pair, [])
        ttexp=TableTextExporter(self.fmap)
        if not node_list:
            return []
        # remove id from data
        fields_proc=[]
        for fie in fields:
            if fie != "id":
                fields_proc.append(fie)
        
        data = []
        for node in node_list:
            if not isinstance(node, TreeNode):
                continue
            if node.i_am != "file":
                continue
            
            row = ttexp._get_node_row(node, fields_proc)
            # append tuples
            data.append(tuple(row))

        return data
    
    def _get_origin_from_nodes(self, mount_serial_pair, mount_serial_dict: dict):
        """
        Get the origin map belonging to one (mount, serial) pair form Treenodes.

        Returns (origin_db,origin_map) tuple.
        """
        node_list = mount_serial_dict.get(mount_serial_pair, [])
        
        origin_db = None
        origin_map = None
        for node in node_list:
            if not isinstance(node, TreeNode):
                continue
            if node.i_am == "map":
                try:
                    (_, _, origin_db, origin_map)=self._info_db_maps(node.info)
                    return origin_db, origin_map
                except:
                    pass
            if node.i_am != "file":
                continue
            # get origins
            if origin_db is None or origin_map is None:
                bl = node.get_bloodline()
                for p_node in bl:
                    # map info retains the origin db and map
                    if p_node.i_am == "map":
                        try:
                            (_, _, origin_db, origin_map)=self._info_db_maps(p_node.info)
                            return origin_db, origin_map
                        except:
                            pass 
        return origin_db, origin_map
    
    def _info_db_maps(self,info):
        """The node's info can have one db_map pair or two. 
        If has one info comes from  origin map. If has 2 pairs then 
        is a temporal map, with a origin map as the second tuple. 
        The first tuple in info is used to build the tree, so loads the nodes 
        from positions 0 and 1.
        """
        temp_db=None
        temp_map=None
        origin_db=None
        origin_map=None
        if isinstance(info,tuple):
            if len(info) == 2:
                (origin_db, origin_map)=info
            elif len(info) == 4:
                (temp_db,temp_map,origin_db, origin_map)=info  
        return temp_db, temp_map, origin_db, origin_map  



        
            

        
        










