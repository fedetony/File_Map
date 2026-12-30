# class_action_provider.py

from dataclasses import dataclass, field
from typing import Callable, Any
from controllers.class_tree_node_manager import TreeNode,TreeManager
from PyQt6.QtGui import QIcon
from functional.class_icons import Icons
import os
from class_file_manipulate import FileManipulate
FM = FileManipulate()
from widgets.class_file_dialogs import *

@dataclass
class ExplorerAction:
    text: str
    callback: Callable[..., Any] | None = None
    shortcut: str | None = None
    icon: QIcon | None = None
    args: tuple = field(default_factory=tuple)
    kwargs: dict = field(default_factory=dict)
    enabled: bool | Callable = True
    visible: bool | Callable = True
    separator_before: bool = False
    tip: str | None = None
    checkable: bool = False
    checked: bool | Callable = False

class TreeActionProvider:
    """
    Base class.
    Override in descendants.
    """
    parent_widget=None
    expanding_many=False
    
    def set_parent_widget(self,parent_widget):
        self.parent_widget=parent_widget

    def get_actions(self, node: TreeNode, tree_manager: TreeManager) -> list[ExplorerAction]:
        return []

    def get_global_actions(self,widget) -> list: 
        return []
    
    def execute_action( self, node, action: ExplorerAction):
          if action.callback:
            action.callback(
                *action.args,
                **action.kwargs
            )
    
    def _expand_many(self,expand_many:bool):
        if self.parent_widget:
            if expand_many:
                self.expanding_many=True
                if hasattr(self.parent_widget,"expanding_many"):
                        self.parent_widget.expanding_many=True  
            else:
                self.expanding_many=False
                if hasattr(self.parent_widget,"expanding_many"):
                    self.parent_widget.expanding_many=False
                if hasattr(self.parent_widget,"filter_service_apply"):
                    self.parent_widget.filter_service_apply()          

class DefaultFileActionProvider(TreeActionProvider):

    def get_actions(self, node: TreeNode, tree_manager: TreeManager) -> list[ExplorerAction]:
        actions = []
        actions.extend([
            ExplorerAction(
                text=f"Select {node.name}",
                callback=tree_manager.set_selected,
                args=(node, True)
            ),

            ExplorerAction(
                text = f"Deselect {node.name}",
                callback = tree_manager.set_selected,
                args = (node, False)
            ),

            ExplorerAction(
                text = f"Select all in {node.parent.name}",
                callback = tree_manager.select_siblings,
                args = (node, True),
                separator_before=True
            ),

            ExplorerAction(
                text = f"Deselect all in {node.parent.name}",
                callback = tree_manager.select_siblings,
                args = (node, False),
                #visible=lambda node: node.i_am == "file", # Callable example
            ),

            ])
        
        return actions
    
    def get_global_actions(self,widget):
        global_actions= [
            ExplorerAction(
                text=None,
                shortcut="Space",
                callback=widget.toggle_current_nodes
            ),
            # ExplorerAction(
            #     text=None,
            #     shortcut="Tab",
            #     callback=widget.autocomplete
            # )
        ]
        return global_actions

class SearchFileActionProvider(TreeActionProvider):
    icons=Icons()
    max_depth_count = 100

    def _reveal_in_explorer(self,node: TreeNode):
        full_path = node.path
        (file_exist, is_file)=FM.validate_path_file(full_path)
        reveal=False
        # if file_exist and is_file:
        #     full_path=FM.extract_path(full_path)
        #     reveal=True
        # elif file_exist and not is_file:
        #     reveal=True
        if file_exist:
            reveal=True
        if reveal:
            a_diag = Dialogs()
            a_diag.explore(full_path,select=True)
    
    def _copy_path(self,node: TreeNode):
        """Copy the current node's path to the clipboard."""
        full_path = node.path
        if node.i_am == "file":
            full_path = os.path.join(full_path,node.name)
        elif node.i_am == "database":
            full_path = str(node.info)
        elif node.i_am == "map":
            full_path = str(node.info)
        QtWidgets.QApplication.clipboard().setText(full_path)
    
    def _start_expand_tree(self,node: TreeNode):
        self._expand_many(True)
        self._expand_tree(node, count = 0)
        self._expand_many(False)

    def _expand_tree(self,node: TreeNode, count = 0 ):
        "Expand all nodes under the node"
        if count > self.max_depth_count:
            return count
        if self.parent_widget:
            
            if hasattr(self.parent_widget,"expand_node"):
                if node.i_am in ("dir","md5"):
                    if not node.loaded:
                        count += 1
                    self.parent_widget.expand_node(node)
                    for child in node.children:
                        count = self._expand_tree(child,count)
        return count
    
    def _start_collapse_tree(self,node: TreeNode):
        self._expand_many(True)
        self._collapse_tree(node)
        self._expand_many(False)

    def _collapse_tree(self,node: TreeNode):
        "Collapse all nodes under the node"
        if self.parent_widget:
            if hasattr(self.parent_widget,"collapse_node"):
                self.parent_widget.collapse_node(node)
                for child in node.children:
                    self._collapse_tree(child)
            
    def _start_select_tree(self,node: TreeNode, tree_manager: TreeManager, selected=True):
        self._expand_many(True)
        self._select_tree(node, tree_manager, selected, count=0)
        self._expand_many(False)

    def _select_tree(self,node: TreeNode, tree_manager: TreeManager, selected=True, count=0):
        "Expand all nodes under the node"
        if self.parent_widget:            
            if hasattr(self.parent_widget,"expand_node"):
                if node.i_am in ("dir","md5"):
                    if count>self.max_depth_count:
                        return count
                    if not node.loaded:
                        count += 1
                    self.parent_widget.expand_node(node)
                    
                    for child in node.children:
                        count = self._select_tree(child,
                                                  tree_manager,
                                                  selected=selected,
                                                  count=count)
                elif node.i_am == "file":
                    tree_manager.set_selected(node,selected)     
        return count       

    def get_actions(self, node: TreeNode, tree_manager: TreeManager) -> list[ExplorerAction]:
        actions = []
        files_dirs_visible = (node.i_am in ("file","dir"))
        actions.extend([
            ExplorerAction(
                text=f"Reveal in explorer {node.name}",
                callback=self._reveal_in_explorer,
                args=(node,),
                icon=self.icons.icon('reveal'),
                visible=lambda node:(node.i_am in ("file","dir") and node.i_exist),
            ),

            ExplorerAction(
                text = f"Copy {node.name} path to Clipboard",
                callback=self._copy_path,
                args=(node,),
                icon=self.icons.icon('clipboard'),
            ),

            ExplorerAction(
                text = f"Expand all in {node.name}|first {self.max_depth_count}(⏳ may take time ⌛)",
                callback = self._start_expand_tree,
                args = (node,),
                icon=self.icons.icon('expand'),
                tip="⏳ Warning: This may take a long time depending on the number of items in the tree ⌛" ,
                visible=lambda node:(node.i_am in ("dir","map","database","md5")),
                separator_before=True,
            ),

            ExplorerAction(
                text = f"Collapse all in {node.name}",
                callback = self._start_collapse_tree,
                icon=self.icons.icon('collapse'),
                visible=lambda node:(node.i_am in ("dir","map","database","md5")),
                args = (node,),
                
            ),
            ExplorerAction(
                text = f"Select all in {node.name}",
                callback = self._start_select_tree,
                args = (node, tree_manager, True),
                icon=self.icons.icon('select'),
                visible=lambda node:(node.i_am in ("dir","map","database","md5")),
                separator_before=True,
            ),

            ExplorerAction(
                text = f"Deselect all in {node.name}",
                callback = self._start_select_tree,
                icon=self.icons.icon('unselect'),
                args = (node, tree_manager, False),
                visible=lambda node:(node.i_am in ("dir","map","database","md5")),
            ),

            # ExplorerAction(
            #     text = f"Deselect all in {node.parent.name}",
            #     callback = tree_manager.toggle_subtree,
            #     icon=self.icons.icon('toggle'),
            #     args = (node, False),
            #     visible=lambda node: (node.i_am in ("file","dir")), # Callable example
            # ),

            ])
        
        return actions
    
    def get_global_actions(self,widget):
        global_actions= [
            ExplorerAction(
                text=None,
                shortcut="Space",
                callback=widget.toggle_current_nodes
            ),
            # Do NOT install Tab as a global shortcut here.
            # Tab is context-sensitive and is handled by the widget
            # that currently owns keyboard focus (e.g. editor/search).
            # A global Tab shortcut causes those widgets to fight over Tab.
            #
            # ExplorerAction(
            #     text=None,
            #     shortcut="Tab",
            #     callback=widget.autocomplete
            # )
        ]
        return global_actions


class BrowseFileActionProvider(TreeActionProvider):
    icons=Icons()
    max_depth_count = 100
    mode="files"
    hide_files=False

    def set_mode(self,mode):
        self.mode=mode
    
    def set_hide_files(self,hide_files):
        self.hide_files=hide_files

    def _reveal_in_explorer(self,node: TreeNode):
        full_path = node.path
        (file_exist, is_file)=FM.validate_path_file(full_path)
        reveal=False

        if file_exist:
            reveal=True
        if reveal:
            a_diag = Dialogs()
            a_diag.explore(full_path,select=True)
    
    def _copy_path(self,node: TreeNode):
        """Copy the current node's path to the clipboard."""
        full_path = node.path
        if node.i_am == "file":
            full_path = os.path.join(full_path,node.name)
        elif node.i_am == "database":
            full_path = str(node.info)
        elif node.i_am == "map":
            full_path = str(node.info)
        QtWidgets.QApplication.clipboard().setText(full_path)
    
    def _start_expand_tree(self,node: TreeNode):
        self._expand_many(True)
        self._expand_tree(node, count = 0)
        self._expand_many(False)

    def _expand_tree(self,node: TreeNode, count = 0 ):
        "Expand all nodes under the node"
        if count > self.max_depth_count:
            return count
        if self.parent_widget:
            if hasattr(self.parent_widget,"expand_node"):
                if node.i_am == "dir":
                    if not node.loaded:
                        count += 1
                    self.parent_widget.expand_node(node)
                    for child in node.children:
                        count = self._expand_tree(child,count)
                elif node.i_am == "file" and self.mode =="dirs":
                    node.hidden = self.hide_files
        return count
    
    def hide_all_files(self, tree_manager: TreeManager,hide_files:bool):
        """hides/shows all files loaded"""
        #self._expand_many(True)
        all_file_nodes=tree_manager.get_nodes_by_attribute("i_am","file")
        self.set_hide_files(hide_files)
        for node in all_file_nodes:
            node.hidden = self.hide_files
        #self._expand_many(False)
    
    def _start_collapse_tree(self,node: TreeNode):
        self._expand_many(True)
        self._collapse_tree(node)
        self._expand_many(False)

    def _collapse_tree(self,node: TreeNode):
        "Expand all nodes under the node"
        if self.parent_widget:
            if hasattr(self.parent_widget,"collapse_node"):
                self.parent_widget.collapse_node(node)
                for child in node.children:
                    self._collapse_tree(child)            
    
    def _start_select_tree(self,node: TreeNode, tree_manager: TreeManager, selected=True):
        self._expand_many(True)
        self._select_tree(node, tree_manager, selected, count=0)
        self._expand_many(False)

    def _select_tree(self,node: TreeNode, tree_manager: TreeManager, selected=True, count=0):
        "Expand all nodes under the node"
        if self.parent_widget:
            # if hasattr(self.parent_widget,"load_node"):
            #     if node.i_am == "dir":
            #         # load node and its children
            #         self.parent_widget.load_node(node, max_level=node.level+1)
            if hasattr(self.parent_widget,"expand_node"):
                if node.i_am == "dir":
                    if self.mode == "dirs":
                        tree_manager.set_selected(node,selected)     
                    if count>self.max_depth_count:
                        return count
                    if not node.loaded:
                        count += 1
                    self.parent_widget.expand_node(node)
                    
                    for child in node.children:
                        count = self._select_tree(child,
                                                  tree_manager,
                                                  selected=selected,
                                                  count=count)                    
                elif node.i_am == "file" and self.mode == "files":
                    # select/deselect only visible nodes/ not filtered
                    if node.hidden == False and not node.filtered:
                        tree_manager.set_selected(node,selected)                       
                elif node.i_am == "file" and self.mode == "dirs":
                    node.hidden = self.hide_files
        return count       

    def get_actions(self, node: TreeNode, tree_manager: TreeManager) -> list[ExplorerAction]:
        actions = []
        files_dirs_visible = (node.i_am in ("file","dir"))
        actions.extend([
            ExplorerAction(
                text=f"Reveal in explorer {node.name}",
                callback=self._reveal_in_explorer,
                args=(node,),
                icon=self.icons.icon('reveal'),
                visible=lambda node:(node.i_am in ("file","dir") and node.i_exist),
            ),

            ExplorerAction(
                text = f"Copy {node.name} path to Clipboard",
                callback=self._copy_path,
                args=(node,),
                icon=self.icons.icon('clipboard'),
            ),

            ExplorerAction(
                text = f"Expand all in {node.name}|first {self.max_depth_count}(⏳ may take time ⌛)",
                callback = self._start_expand_tree,
                args = (node,),
                icon=self.icons.icon('expand'),
                tip="⏳ Warning: This may take a long time depending on the number of items in the tree ⌛" ,
                visible=lambda node:(node.i_am in ("dir","map","database")),
                separator_before=True,
            ),

            ExplorerAction(
                text = f"Collapse all in {node.name}",
                callback = self._start_collapse_tree,
                icon=self.icons.icon('collapse'),
                visible=lambda node:(node.i_am in ("dir","map","database")),
                args = (node,),                
            ),

            ExplorerAction(
                text = f"Select all in {node.name}",
                callback = self._start_select_tree,
                args = (node, tree_manager, True),
                icon=self.icons.icon('select'),
                visible=lambda node:(node.i_am in ("dir","map","database")),
                separator_before=True,
            ),

            ExplorerAction(
                text = f"Deselect all in {node.name}",
                callback = self._start_select_tree,
                icon=self.icons.icon('unselect'),
                args = (node, tree_manager, False),
                visible=lambda node:(node.i_am in ("dir","map","database")),
            ),

            # ExplorerAction(
            #     text = f"Deselect all in {node.parent.name}",
            #     callback = tree_manager.toggle_subtree,
            #     icon=self.icons.icon('toggle'),
            #     args = (node, False),
            #     visible=lambda node: (node.i_am in ("file","dir")), # Callable example
            # ),

            ])
        
        return actions
    
    def get_global_actions(self,widget):
        global_actions= [
            ExplorerAction(
                text=None,
                shortcut="Space",
                callback=widget.toggle_current_nodes
            ),
            # Do NOT install Tab as a global shortcut here.
            # Tab is context-sensitive and is handled by the widget
            # that currently owns keyboard focus (e.g. editor/search).
            # A global Tab shortcut causes those widgets to fight over Tab.
            #
            # ExplorerAction(
            #     text=None,
            #     shortcut="Tab",
            #     callback=widget.autocomplete
            # )
        ]
        return global_actions

class RepDupActionProvider(SearchFileActionProvider):

    def _keep_only_this(self, node: TreeNode, tree_manager: TreeManager):
        """Select this file and deselect its siblings."""
        if node.i_am != "file" or node.parent is None:
            return
        if node.hidden:
            return
        if node.filtered:
            return
        
        group = node.parent

        if group.i_am != "md5":
            return

        for sibling in group.children:
            tree_manager.set_selected(sibling, sibling is node)

        if self.parent_widget:
            self.parent_widget.refresh()

    def get_actions(
        self,
        node: TreeNode,
        tree_manager: TreeManager,
    ) -> list[ExplorerAction]:

        actions = super().get_actions(node, tree_manager)

        if node.i_am == "file" and node.parent is not None:
            if node.parent.i_am == "md5":
                actions.extend([
                    ExplorerAction(
                        text="Keep only this copy",
                        callback=self._keep_only_this,
                        args=(node, tree_manager),
                        icon=self.icons.icon("pin"),
                        separator_before=True,
                    ),
                ])

        return actions