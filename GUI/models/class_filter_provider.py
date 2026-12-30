# class_filter_provider.py

from controllers.class_filemap_cli_manager import (
    FileMapCliManager,
    FileMapper,
    SQLiteDatabase,
    DataManage)

from widgets.class_filter_widget import TreeFilterWidget, NodeFilterManager
# from models.class_enums_definitions import SelectionByTypeMode

from typing import Iterable
import os

from models.class_filter_data import (
    FilterData,
    FilterField,
    FILTER_FIELDS,
)
from controllers.class_tree_node_manager import (
    TreeManager,
    TreeNode,
)


class FilterProvider(NodeFilterManager):
    
    tree_manager=None
    widget=None

    def get_fields(self):
        raise NotImplementedError

    def apply_from_widget(self, tree_manager):
        raise NotImplementedError
    
    def apply_from_widget_to_node(self,node,tree_manager):
        raise NotImplementedError


class DefaultFilterProvider(FilterProvider):
    """
    Default provider for TreeExplorer filtering.

    Owns:
        - Filter field definitions
        - Filter definitions
        - TreeFilterWidget
        - Filter application lifecycle

    The Explorer only interacts with this provider.
    """

    def __init__(
        self,
        fields: Iterable[FilterField] | None = None,
    ):
        self.fields = list(fields or FILTER_FIELDS)
        self.filters = {}
        self.expression = None
        self.default_filtered: list[TreeNode] = []

        self.fmap = None
        self.tree_manager = None

        self.widget = None
        self.parent = None

    # ==================================================
    # SETTERS
    # ==================================================
    def set_default_filtered(self, default_filtered:list[TreeNode]):
        self.default_filtered=default_filtered

    def set_widget(self, widget):
        self.widget=widget
    
    def set_parent(self, parent):
        self.parent=parent

    def set_tree_manager(self, tree_manager):
        self.tree_manager = (
            tree_manager
            if isinstance(tree_manager, TreeManager)
            else None
        )

    def set_filemap(self, fmap):
        self.fmap = (
            fmap
            if isinstance(fmap, FileMapCliManager)
            else None
        )

        # Database-dependent fields can be added here.
        if self.fmap is not None:
            self.refresh_database_fields()
    
    # ==================================================
    # FMAP
    # ==================================================
    def _get_fm(self,node:TreeNode)->FileMapper:
        fm=None
        if node.i_am == "root":
            return fm
        elif node.i_am == "database" and node.info:
            database = node.info
            fm=self.fmap.cma.get_file_map(database)
        elif node.i_am == "map" and node.info:
            db_map_pair = node.info
            fm=self.fmap.cma.get_file_map(db_map_pair[0])
        else:
            bl=node.get_bloodline()
            if bl and len(bl)>2: #root->db->map
                db_map_pair = bl[2].info
                if not db_map_pair:
                    return None
                fm=self.fmap.cma.get_file_map(db_map_pair[0])                
        return fm
    
    def _get_db_map_pair(self,node:TreeNode)->tuple[str]:
        db_map_pair=None
        if node.i_am == "root":
            return db_map_pair
        elif node.i_am == "database" and node.info:
            database = node.info
            node.db=database
            db_map_pair = None
        elif node.i_am == "map" and node.info:
            node.db=node.info[0]
            node.map=node.info[1]
            return node.info
        else:
            # db_map_pair=(node.parent.db,node.parent.map)
            bl=node.get_bloodline()
            if bl and len(bl)>2: #root->db->map
                if not bl[2].info:
                    return None
                node.db=bl[2].info[0]
                node.map=bl[2].info[1]
                return bl[2].info
        return db_map_pair

    def get_db_fields_dict(self)->list:
        """
        Get the fields dictionary.
        """
        if self.fmap is None:
            return
        if not isinstance(self.tree_manager,TreeManager):
            return
        loaded_nodes=self.tree_manager.get_loaded_nodes()
        for node in loaded_nodes:
            if node.i_am in ("database"):
                map_list=self.fmap.cma.get_maps_in_db(node.db)
                fm=self.fmap.cma.get_file_map(node.db)
                if fm and map_list:
                    return fm.db.get_column_list_of_table(map_list[0])                    
            if node.i_am in ("file","map"):
                db_map_pair=self._get_db_map_pair(node)
                if db_map_pair and db_map_pair[0] and db_map_pair[1]:
                    fm=self.fmap.cma.get_file_map(db_map_pair[0])
                    if fm and map_list:
                        return fm.db.get_column_list_of_table(db_map_pair[1])                    
                else:
                    break
        return []

    def refresh_database_fields(self):
        """
        Add fields exposed by the database maps.
        """

        if self.fmap is None:
            return
        if not isinstance(self.tree_manager,TreeManager):
            return
                        
        f_list= self.get_db_fields_dict()            
        fields_list = []
        for field in f_list:
            fields_list.append(f"info.{field}")

        self.add_fields(fields_list)
        # add the fields to helper to process them
        self.widget.set_database_fields(f_list)
    
    # ==================================================
    # FIELD MANAGEMENT
    # ==================================================
    def get_fields(self):
        return [
            field for field in self.fields
            if field.enabled
        ]

    def set_fields(self, fields):
        self.fields = list(fields)

    def add_fields(self, fields:list):
        existing = {
            field.key for field in self.fields
        }

        for field in fields:
            if field not in existing:
                self.fields.append(field)
                existing.add(field)

    def get_field(self, key):
        return next(
            (
                field for field in self.fields
                if field.key == key
            ),
            None
        )

    # ==================================================
    # WIDGET MANAGEMENT
    # ==================================================

    def create_widget(
        self,
        parent=None,
        tree_manager=None,
    ):
        """
        Create the actual filter widget.

        The widget is owned by the provider,
        not by ExplorerTreeWidget.
        """

        if self.widget is not None:
            return self.widget

        self.parent = parent
        self.tree_manager = tree_manager

        self.widget = TreeFilterWidget(
            filter_manager=self,
            filter_helper=None,
            tree_manager=tree_manager,
            parent=parent,
        )

        self.set_filter_types_in_helper()

        return self.widget

    def get_widget(self):
        return self.widget
    
    def set_filter_types_in_helper(self):
        if self.widget is None:
            return
        f_h=self.widget.filter_helper
        not_apply_list=["database", "map", "root"]
        f_h.set_not_apply_i_am(not_apply_list)

    def apply_from_widget(self,tree_manager):
        """
        Apply filters requested by the UI.
        """
        if self.widget is None or not self.tree_manager:
            return [],{}
        f_h=self.widget.filter_helper
        f_h.set_tree_manager(tree_manager)
        if self.widget.is_filter_applied:
            return f_h.apply_filters()            
        else:
            return f_h.clear()
    
    def apply_from_widget_to_node(self,node:TreeNode,tree_manager):
        """
        Apply filters requested by the UI.
        """
        if self.widget is None or not self.tree_manager:
            return [],{}
        f_h=self.widget.filter_helper
        f_h.set_tree_manager(tree_manager)
        if self.widget.is_filter_applied:  
            return f_h.apply_incremental(node)           
        else:            
            return f_h.clear()
    
    def _directory_has_matching_records(
        self,
        node: TreeNode,
        where_filter: str,
    ) -> bool:

        fm = self._get_fm(node)

        if fm is None:
            return False

        a_map = node.map
        ext_path = node.itempath

        if ext_path and not ext_path.endswith(os.sep):
            ext_path += os.sep

        sep = "'" + os.sep + "'"
        rep = "char(92)" if os.sep == "/" else "'/'"

        where_path = (
            f"replace(filepath, {rep}, {sep}) LIKE "
            + fm.db.quotes(ext_path + "%")
        )

        where = f"({where_path}) AND ({where_filter})"

        result = fm.db.get_data_from_table(
            a_map,
            "1",
            where,
            limit=1,  # If supported by your database wrapper.
        )

        return bool(result)
    
#     def set_subtree_predicate(self, predicate):
#         """
#         Set an optional predicate to determine whether
#         a node's subtree contains a matching item.
#         """
#         self.subtree_predicate = predicate
    
# class DatabaseFilterProvider(DefaultFilterProvider):

#     def __init__(self, fields=None):
#         super().__init__(fields)

#         self.db_structurer = None

#     def set_database_structurer(self, structurer):
#         self.db_structurer = structurer

#         self.set_subtree_predicate(
#             self.database_subtree_matches
#         )    
    
#     def database_subtree_matches(self, node:TreeNode, value):

#         if self.db_structurer is None:
#             return False

#         # Database-backed descendant matching
#         # using node.db, node.map and node.itempath

#         return self.db_structurer.subtree_matches(
#             node
#         )
        