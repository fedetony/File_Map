# class_filter_provider.py

from controllers.class_filemap_cli_manager import (
    FileMapCliManager,
    FileMapper,
    SQLiteDatabase,
    DataManage)

from widgets.class_filter_widget import TreeFilterWidget, NodeFilterManager
# from models.class_enums_definitions import SelectionByTypeMode

from typing import Iterable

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

    # selectionbytypemode=SelectionByTypeMode.ANY
    
    # def set_selectionbytypemode(self,selectionbytypemode:SelectionByTypeMode):
    #     self.selectionbytypemode=selectionbytypemode

    def get_fields(self):
        raise NotImplementedError

    def apply_filter(self, filters):
        raise NotImplementedError

    def apply_from_widget(self, tree_manager):
        raise NotImplementedError

    def clear_filter(self, tree_manager):
        raise NotImplementedError

    def on_tree_loaded(self,tree_manager):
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
        self.default_hidden: list[TreeNode] = []

        self.fmap = None
        self.tree_manager = None

        self.widget = None
        self.parent = None

    # ==================================================
    # SETTERS
    # ==================================================
    def set_default_hidden(self, default_hidden:list[TreeNode]):
        self.default_hidden=default_hidden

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

    def get_db_fields_dict(self)->dict:
        """
        Get the fields dictionary.
        """
        if self.fmap is None:
            return
        if not isinstance(self.tree_manager,TreeManager):
            return
        loaded_nodes=self.tree_manager.get_loaded_nodes()
        for node in loaded_nodes:
            if node.i_am in ("file","map"):
                db_map_pair=self._get_db_map_pair(node)
                if db_map_pair and db_map_pair[0] and db_map_pair[1]:
                    return self.fmap.cma.get_map_info_as_dict(db_map_pair[0],db_map_pair[1])
                else:
                    break
        return {}

    def refresh_database_fields(self):
        """
        Add fields exposed by the database maps.
        """

        if self.fmap is None:
            return
        if not isinstance(self.tree_manager,TreeManager):
            return
                        
        fields_dict= self.get_db_fields_dict()            
        fields_list = []
        for field in fields_dict.keys():
            fields_list.append(f"info.{field}")

        self.add_fields(fields_list)
    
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

    def add_fields(self, fields):
        existing = {
            field.key for field in self.fields
        }

        for field in fields:
            if field.key not in existing:
                self.fields.append(field)
                existing.add(field.key)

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
            matched=f_h.apply_single_node(node)            
            return f_h.tree_manager.get_nodes_by_attribute("hidden",True),{}
        else:
            return f_h.clear()
    
        