# class_filter_provider.py

from controllers.class_filemap_cli_manager import (
    FileMapCliManager,
    FileMapper,
    SQLiteDatabase,
    DataManage)

# from widgets.class_filter_widget import TreeFilterWidget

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


class FilterProvider:

    def get_fields(self):
        raise NotImplementedError

    def get_filters(self):
        raise NotImplementedError

    def apply_filter(self, filters, tree_manager):
        raise NotImplementedError

    def clear_filter(self, tree_manager):
        raise NotImplementedError

    def on_tree_loaded(self, tree_manager):
        raise NotImplementedError





# class DefaultFilterProvider(FilterProvider):
#     """
#     Default provider for TreeExplorer filtering.

#     Owns:
#         - Filter field definitions
#         - Filter definitions
#         - TreeFilterWidget
#         - Filter application lifecycle

#     The Explorer only interacts with this provider.
#     """

#     def __init__(
#         self,
#         fields: Iterable[FilterField] | None = None,
#     ):
#         self.fields = list(fields or FILTER_FIELDS)
#         self.filters: list[FilterData] = []

#         self.fmap = None
#         self.tree_manager = None

#         self.widget = None
#         self.parent = None

#     # ==================================================
#     # FIELD MANAGEMENT
#     # ==================================================

#     def set_filemap(self, fmap):
#         self.fmap = (
#             fmap
#             if isinstance(fmap, FileMapCliManager)
#             else None
#         )

#         # Database-dependent fields can be added here.
#         if self.fmap is not None:
#             self.refresh_database_fields()
    
#     def _get_fm(self,node:TreeNode)->FileMapper:
#         fm=None
#         if node.i_am == "root":
#             return fm
#         elif node.i_am == "database" and node.info:
#             database = node.info
#             fm=self.fmap.cma.get_file_map(database)
#         elif node.i_am == "map" and node.info:
#             db_map_pair = node.info
#             fm=self.fmap.cma.get_file_map(db_map_pair[0])
#         else:
#             bl=node.get_bloodline()
#             if bl and len(bl)>2: #root->db->map
#                 db_map_pair = bl[2].info
#                 if not db_map_pair:
#                     return None
#                 fm=self.fmap.cma.get_file_map(db_map_pair[0])                
#         return fm
    
#     def _get_db_map_pair(self,node:TreeNode)->tuple[str]:
#         db_map_pair=None
#         if node.i_am == "root":
#             return db_map_pair
#         elif node.i_am == "database" and node.info:
#             database = node.info
#             node.db=database
#             db_map_pair = None
#         elif node.i_am == "map" and node.info:
#             node.db=node.info[0]
#             node.map=node.info[1]
#             return node.info
#         else:
#             # db_map_pair=(node.parent.db,node.parent.map)
#             bl=node.get_bloodline()
#             if bl and len(bl)>2: #root->db->map
#                 if not bl[2].info:
#                     return None
#                 node.db=bl[2].info[0]
#                 node.map=bl[2].info[1]
#                 return bl[2].info
#         return db_map_pair

#     def refresh_database_fields(self):
#         """
#         Add fields exposed by the database maps.
#         """

#         if self.fmap is None:
#             return
        
#         db_map_pair=self._get_db_map_pair(node)
#         fm = self._get_fm(node)
#         #info_field_list = fm.db.get_column_list_of_table(fm.mapper_reference_table)
#         fields_list = fm.db.get_column_list_of_table(db_map_pair[1])

#         self.add_fields(fields_list)

#     def get_fields(self):
#         return [
#             field for field in self.fields
#             if field.enabled
#         ]

#     def set_fields(self, fields):
#         self.fields = list(fields)

#     def add_fields(self, fields):
#         existing = {
#             field.key for field in self.fields
#         }

#         for field in fields:
#             if field.key not in existing:
#                 self.fields.append(field)
#                 existing.add(field.key)

#     def get_field(self, key):
#         return next(
#             (
#                 field for field in self.fields
#                 if field.key == key
#             ),
#             None
#         )

#     # ==================================================
#     # FILTER MANAGEMENT
#     # ==================================================

#     def get_filters(self):
#         return list(self.filters)

#     def add_filter(self, filter_data):
#         if not isinstance(filter_data, FilterData):
#             raise TypeError("Expected FilterData.")

#         self.remove_filter(filter_data.id)
#         self.filters.append(filter_data)

#     def remove_filter(self, filter_id):
#         original = len(self.filters)

#         self.filters = [
#             item for item in self.filters
#             if item.id != filter_id
#         ]

#         return len(self.filters) != original

#     def clear_filters(self):
#         self.filters.clear()

#     def enable_filter(self, filter_id, enabled):
#         for item in self.filters:
#             if item.id == filter_id:
#                 item.enabled = enabled
#                 return True

#         return False

#     # ==================================================
#     # WIDGET MANAGEMENT
#     # ==================================================

#     def create_widget(
#         self,
#         parent=None,
#         tree_manager=None,
#     ):
#         """
#         Create the actual filter widget.

#         The widget is owned by the provider,
#         not by ExplorerTreeWidget.
#         """

#         if self.widget is not None:
#             return self.widget

#         self.parent = parent
#         self.tree_manager = tree_manager

#         self.widget = TreeFilterWidget(
#             filter_manager=self,
#             filter_helper=None,
#             fmap=self.fmap,
#             tree_manager=tree_manager,
#             parent=parent,
#         )

#         self.connect_widget()

#         return self.widget

#     def get_widget(self):
#         return self.widget

#     def connect_widget(self):
#         if self.widget is None:
#             return

#         self.widget.applyRequested.connect(
#             self.apply_from_widget
#         )

#         self.widget.filtersChanged.connect(
#             self.sync_filters_from_widget
#         )

#     def sync_filters_from_widget(self):
#         """
#         Synchronize the provider with the widget.

#         Adapt get_filters() to the actual widget API.
#         """

#         if self.widget is None:
#             return

#         self.filters = list(
#             self.widget.get_filters()
#         )

#     def apply_from_widget(self):
#         """
#         Apply filters requested by the UI.
#         """

#         if self.widget is None:
#             return

#         self.sync_filters_from_widget()

#         if self.tree_manager is not None:
#             self.apply(self.tree_manager)

#     # ==================================================
#     # FILTER EVALUATION
#     # ==================================================

#     def matches(self, node):
#         for filter_data in self.filters:

#             if not filter_data.enabled:
#                 continue

#             if not filter_data.matches(node):
#                 return False

#         return True

#     # ==================================================
#     # VISIBILITY
#     # ==================================================

#     def apply_to_node(self, node):
#         if not node.loaded:
#             return False

#         visible = self.matches(node)

#         node.hidden = not visible

#         return visible

#     def apply_to_subtree(self, node):
#         if node.loaded:
#             self.apply_to_node(node)

#         for child in node.children:
#             self.apply_to_subtree(child)

#     def apply_filter(self, filters, tree_manager):
#         self.filters = list(filters)
#         self.tree_manager = tree_manager

#         return self.apply(tree_manager)

#     def apply(self, tree_manager):
#         if not isinstance(tree_manager, TreeManager):
#             raise TypeError("Expected TreeManager.")

#         updated = 0

#         for node in tree_manager.all_nodes:
#             if not node.loaded:
#                 continue

#             self.apply_to_node(node)
#             updated += 1

#         return updated

#     def clear_filter(self, tree_manager):
#         self.filters.clear()

#         updated = 0

#         for node in tree_manager.all_nodes:
#             if not node.loaded:
#                 continue

#             node.hidden = False
#             updated += 1

#         return updated

#     # ==================================================
#     # LAZY LOADING
#     # ==================================================

#     def on_tree_loaded(self, tree_manager):
#         self.tree_manager = tree_manager
#         return self.apply(tree_manager)

#     def on_subtree_loaded(self, node):
#         self.apply_to_subtree(node)


# class DefaultFilterProvider(FilterProvider):
#     """
#     Default provider for TreeExplorer filtering.

#     Responsibilities:
#         - Expose available filter fields.
#         - Maintain active filters.
#         - Evaluate filters on loaded nodes.
#         - Update node.hidden only.
#         - Reapply filters after lazy loading.
#     """

#     def __init__(
#         self,
#         fields: Iterable[FilterField] | None = None,
#     ):
#         self.fields = list(fields or FILTER_FIELDS)
#         self.filters: list[FilterData] = []

#     # --------------------------------------------------
#     # FIELD MANAGEMENT
#     # --------------------------------------------------

#     def set_filemap(self,fmap):        
#         if isinstance(fmap,FileMapCliManager):
#             self.fmap = fmap
#         else:
#             self.fmap = None

#     def get_fields(self) -> list[FilterField]:
#         return [
#             field for field in self.fields
#             if field.enabled
#         ]

#     def set_fields(self, fields: Iterable[FilterField]):
#         self.fields = list(fields)

#     def add_fields(self, fields: Iterable[FilterField]):
#         existing = {field.key for field in self.fields}

#         for field in fields:
#             if field.key not in existing:
#                 self.fields.append(field)
#                 existing.add(field.key)

#     def get_field(self, key: str) -> FilterField | None:
#         return next(
#             (field for field in self.fields if field.key == key),
#             None
#         )

#     # --------------------------------------------------
#     # FILTER MANAGEMENT
#     # --------------------------------------------------

#     def get_filters(self) -> list[FilterData]:
#         return list(self.filters)

#     def add_filter(self, filter_data: FilterData):
#         if not isinstance(filter_data, FilterData):
#             raise TypeError("Expected FilterData.")

#         self.remove_filter(filter_data.id)
#         self.filters.append(filter_data)

#     def remove_filter(self, filter_id: str) -> bool:
#         original = len(self.filters)

#         self.filters = [
#             item for item in self.filters
#             if item.id != filter_id
#         ]

#         return len(self.filters) != original

#     def clear_filters(self):
#         self.filters.clear()

#     def enable_filter(self, filter_id: str, enabled: bool):
#         for item in self.filters:
#             if item.id == filter_id:
#                 item.enabled = enabled
#                 return True

#         return False

#     # --------------------------------------------------
#     # FILTER EVALUATION
#     # --------------------------------------------------

#     def matches(self, node: TreeNode) -> bool:
#         """
#         All enabled filters must match.
#         """

#         for filter_data in self.filters:

#             if not filter_data.enabled:
#                 continue

#             if not filter_data.matches(node):
#                 return False

#         return True

#     # --------------------------------------------------
#     # VISIBILITY
#     # --------------------------------------------------

#     def apply_to_node(self, node: TreeNode) -> bool:
#         """
#         Apply active filters to one loaded node.

#         Returns True when the node matches.
#         """

#         if not node.loaded:
#             return False

#         visible = self.matches(node)

#         node.hidden = not visible

#         return visible

#     def apply_to_subtree(self, node: TreeNode):
#         """
#         Apply filters to loaded nodes in a subtree.
#         """

#         if node.loaded:
#             self.apply_to_node(node)

#         for child in node.children:
#             self.apply_to_subtree(child)

#     def apply_filter(self, filters, tree_manager: TreeManager):
#         """
#         Replace active filters and apply them to the tree.
#         """

#         self.filters = list(filters)

#         return self.apply(tree_manager)

#     def apply(self, tree_manager: TreeManager):
#         """
#         Apply current filters to all registered nodes.
#         """

#         if not isinstance(tree_manager, TreeManager):
#             raise TypeError("Expected TreeManager.")

#         updated = 0

#         for node in tree_manager.all_nodes:

#             if not node.loaded:
#                 continue

#             self.apply_to_node(node)
#             updated += 1

#         return updated

#     def clear_filter(self, tree_manager: TreeManager):
#         """
#         Clear filtering and restore visibility.

#         Does not modify any other node state.
#         """

#         self.filters.clear()

#         updated = 0

#         for node in tree_manager.all_nodes:

#             if not node.loaded:
#                 continue

#             node.hidden = False
#             updated += 1

#         return updated

#     # --------------------------------------------------
#     # LAZY LOADING
#     # --------------------------------------------------

#     def on_tree_loaded(self, tree_manager: TreeManager):
#         """
#         Reapply current filters after loading.
#         """

#         return self.apply(tree_manager)

#     def on_subtree_loaded(self, node: TreeNode):
#         """
#         Apply current filters to a newly loaded subtree.
#         """

#         self.apply_to_subtree(node)
