# class_provier_engine.py:
import os
from class_autocomplete_input import AutocompletePathFile
from class_file_manipulate import FileManipulate
from controllers.class_tree_node_manager import TreeNode, TreeManager

FM = FileManipulate()
AC = AutocompletePathFile('', FM.get_app_path(),absolute_path=True, verbose=False , inquire=False)
   
class ProviderEngine:
    """Class uses Filemanipulate to verify a path exists, 
    if loader is not active path you can replace this to verify your path"""
    def verify_path(self,pathfile)->tuple[bool]:
        """Validate the input file with path.

        Args
        pathfilepath : str
        The input path and file name to be validated.

        Returns
        tuple[bool]
        (file_exist, is_file)"""
        return False, False
    
    def get_possible_path_list(self,path)->list[str]:
        """Use glob to find similar paths with patterns

        Args:
            path (str): path as pattern

        Returns:
            list: list of patterns found
        """
        return []
    
    def get_label_text(self)->str:
        """ Set the text of label over Treeview on path change event
        Returns:
            str: Text to display 
        """
        return ""
    
    def autocomplete_path(self, a_path_file)->str:
        """Autocompletes the paths. If only one possibility, will autocomplete. If many possibilities, will find

        Args:
            a_path_file (str): path to autocomplete

        Returns:
            str: autocompleted path
        """
        return ""
    
    def list_items_in_path(self,path)->list[str]:
        """returns directories and files in path"""
        return []
    
    def path_to_list(self, path)->list:
        """Converts a path string in a list"""
        return FM.path_to_list(path)
    
    def get_valid_path_from_text(self, txt):
        """Returns a valid path from the user text"""
        return "", "", ""
    
    def normalize_path(self,path:str)->str:
        return os.path.normpath(path)
    
    def set_default_path(self,path):
        (file_exist, is_file)=FM.validate_path_file(path)
        if file_exist and not is_file:
            AC.base_path=path
    
    def get_app_path(self):
        return FM.get_app_path()
    
    def get_autocomplete_data(self, path):
        return "", [], []
    
    def get_initial_letters(self, options):
        return AC.get_initial_letters(options)
    
    def join_ac_path_and_option(self,a_path,an_option)->str:
        if a_path is None:
            a_path=""
        if an_option is None:
            an_option = ""
        
        return str(a_path)+ str(an_option)
    

    def get_option_display_text(self, path: str) -> str:
        """Returns the text displayed for an option."""
        return str(path)

    def get_option_path(self, current_path, option) -> str:
        """Resolves an option into its complete path."""
        return self.join_ac_path_and_option(
            current_path, option
        )

    def normalize_selected_option(self, path: str) -> str:
        """Normalizes a selected option before displaying it."""
        return self.normalize_path(path)

    def should_append_separator(self, path: str) -> bool:
        """Whether the selected path requires a trailing separator."""
        return False

    def append_path_separator(self, path: str) -> str:
        """Appends the provider-specific separator."""
        return path
    
    def get_full_path_of_node(self,node:TreeNode) -> str:
        if not isinstance(node,TreeNode):
            return ""
        if node.i_am == "file":
            return os.path.join(node.path, node.name)
        return node.path

    def get_options_list(self, path:str) -> list[str]:
        return []
        
    

class DefaultProviderEngine(ProviderEngine):
    """Class uses Filemanipulate to verify a path exists, 
    if loader is not active path you can replace this to verify your path"""

    def get_option_display_text(self, path):
        return os.path.basename(
            path.rstrip(os.sep)
        )

    def get_option_path(self, current_path, option):
        return os.path.join(current_path, option)

    def normalize_selected_option(self, path):
        return os.path.normpath(path)

    def should_append_separator(self, path):
        return os.path.isdir(path)

    def append_path_separator(self, path):
        if not path.endswith(os.sep):
            path += os.sep
        return path
    
    def verify_path(self,pathfile):
        """Validate the input file with path.

        Args
        pathfilepath : str
        The input path and file name to be validated.

        Returns
        tuple[bool]
        (file_exist, is_file)"""
        return FM.validate_path_file(pathfile)
    
    def get_possible_path_list(self,path):
        """Use glob to find similar paths with patterns

        Args:
            path (str): path as pattern

        Returns:
            list: list of patterns found
        """
        options_list=AC._get_possible_path_list(path)
        return [
            os.path.abspath(opt)
            for opt in options_list
            if os.path.exists(opt)
        ]
    
    def join_ac_path_and_option(self,a_path,an_option):
        if a_path is None:
            a_path=""
        if an_option is None:
            return a_path
        return os.path.join(a_path, an_option)
    
    def autocomplete_path(self, a_path_file):
        """Autocompletes the paths. If only one possibility, will autocomplete. If many possibilities, will find

        Args:
            a_path_file (str): path to autocomplete

        Returns:
            str: autocompleted path
        """
        return AC.autocomplete_path(a_path_file)
         
    
    def list_items_in_path(self,path):
        """returns directories and files in path"""
        try:
            return os.listdir(path)
        except:
            pass
        return []
    
    def path_to_list(self, path):
        """Converts a path string in a list (does not include mountpoint)
            Args
            path : str
            path to make list

            Returns
            list[str]
            path as list separated
        """
        return FM.path_to_list(path)
        
    def get_valid_path_from_text(self, txt):
        """Returns a valid path from the user text

        Args:
            txt (str): user string

        Returns:
            str: last valid path within string
        """
        mount=""
        path_nm=""
        try:
            txt=os.path.normpath(txt)
            [mount,path_nm]=FM.split_filepath_and_mountpoint(txt)
            file_exist, is_file=FM.validate_path_file(txt)
            if file_exist:
                return txt, mount, path_nm 
            file=FM.extract_filename(txt,True)
            path=FM.extract_path(txt,True)
            file_exist, is_file=FM.validate_path_file(path)
            if file_exist:
                return path, mount, path_nm 
            ppath=FM.extract_parent_path(txt,True)
            
            file_exist, is_file=FM.validate_path_file(ppath)
            if file_exist:
                return ppath, mount, path_nm 
        except:
            pass
        return "", mount, path_nm
    
    def get_autocomplete_data(self, path):

        completed, options, matches = AC.get_autocomplete_data(path)

        matches = [
            os.path.abspath(item)
            for item in matches
        ]

        return completed, options, matches
    
    def get_options_list(self, path:str):
        (file_exist, is_file)=FM.validate_path_file(path)
        if file_exist and not is_file:
            extpath=path
        else:
            extpath=FM.extract_path(path,True)
        return [
            self.get_option_display_text(single_path)
            for single_path in self.list_items_in_path(extpath)
        ]


class DBProviderEngine(ProviderEngine):
    """Class uses Nodes and Treemanager"""

    def set_tree_manager(self,tree_manager:TreeManager):
        self.tree_manager:TreeManager = tree_manager
    
    def set_loading_callback(self,callback):
        self.loading_callback = callback

    def get_option_display_text(self, path):
        return FM.extract_filename(path, True)

    def get_option_path(self, current_path, option):
        return self.join_ac_path_and_option(current_path, option)

    def normalize_selected_option(self, path):
        return os.path.normpath(path)

    def should_append_separator(self, path):
        new_path,fn=self._get_path_in_tree_format(path)
        if fn:
            node_list = self.tree_manager.get_nodes_by_attribute(
            "path", path)
        else:
            node_list = self.tree_manager.get_nodes_by_attribute(
                "path", new_path)
        if not node_list:
            return False
        return node_list[0].i_am == "dir"

    def append_path_separator(self, path):
        if not path.endswith(os.sep):
            path += os.sep
        return path
    
    def verify_path(self, pathfile):
        new_path,fn=self._get_path_in_tree_format(pathfile)
        node_list = self.tree_manager.get_nodes_by_attribute(
            "path", new_path)            
        if not node_list:
            return False, False
        node = node_list[0]
        if fn:
            True, True
        return True, False
    
    def _get_path_in_tree_format(self,path:str):
        """Database paths do not end in / """
        if path.endswith(os.sep):
            new_path=path[:-1]
            fn=""
        else:
            new_path = FM.extract_path(path, False)
            fn=FM.extract_filename(path,True)
        return new_path, fn
    
    def get_possible_path_list(self, path:str) ->list[str]:
        new_path,fn=self._get_path_in_tree_format(path)
        node_list = self.tree_manager.get_nodes_by_attribute(
            "path", new_path
        )
        for node in node_list:
            if not node.loaded:
                self._trigger_loading(node)
        paths = []
        for node in node_list:
            if node.hidden or node.filtered:
                continue
            full_path=self.get_full_path_of_node(node)
            if full_path == new_path:
                if path in full_path:
                    paths.append(full_path)
            for child in node.children:
                if (not isinstance(child, TreeNode) or not child.path 
                    or child.hidden or child.filtered):
                    continue
                full_child_path=self.get_full_path_of_node(child)
                if not fn and new_path in full_child_path:
                    paths.append(full_child_path)
                if fn and path in full_child_path:
                    paths.append(full_child_path)

        return list(dict.fromkeys(paths))
    
    def get_options_list(self, path:str) -> list[str]:
        new_path,fn=self._get_path_in_tree_format(path)
        node_list = self.tree_manager.get_nodes_by_attribute(
            "path", new_path
        )
        
        for node in node_list:
            if not node.loaded:
                self._trigger_loading(node)
        options = []
        for node in node_list:    
            if node.hidden or node.filtered:
                continue    
            full_path=self.get_full_path_of_node(node)
            if str(full_path).startswith(path):
                remainder = full_path[len(path):] 
                if remainder:
                    options.append(remainder)
            for child in node.children:
                if (not isinstance(child, TreeNode) or not child.path 
                    or child.hidden or child.filtered):
                    continue
                full_child_path=self.get_full_path_of_node(child)
                if full_child_path.startswith(new_path) and not fn:
                    remainder = full_child_path[len(new_path)+1:] # exclude separator
                    if remainder:
                        options.append(remainder)
                elif fn and full_child_path.startswith(path):
                    remainder = full_child_path[len(path):] 
                    if remainder:
                        options.append(remainder)

        return list(dict.fromkeys(options))
    
    def _trigger_loading(self,node:TreeNode):
        if hasattr(self,"loading_callback"):
            self.loading_callback(node)
    
    def _get_nodes_with_path(self, path) -> list[TreeNode]:
        new_path,fn=self._get_path_in_tree_format(path)
        node_list = self.tree_manager.get_nodes_by_attribute(
            "path", new_path
        )
        for node in node_list:
            if not node.loaded:
                self._trigger_loading(node)
        nodes = []
        for node in node_list:
            if node.hidden or node.filtered:
                continue
            full_path=self.get_full_path_of_node(node)
            if full_path == path:
                nodes.append(node)
                continue
            if full_path == new_path and not fn:
                nodes.append(node)
            for child in node.children:
                if (not isinstance(child, TreeNode) or not child.path 
                    or child.hidden or child.filtered):
                    continue
                full_child_path=self.get_full_path_of_node(child)
                if path in full_child_path:
                    nodes.append(child)

        return list({node.id: node for node in nodes}.values())
    
    def join_ac_path_and_option(self, a_path, an_option) -> str:
        if a_path is None:
            a_path = ""
        if an_option is None:
            an_option = ""
        return str(a_path) + str(an_option)
    
    def autocomplete_path(self, a_path_file):
        """Autocompletes the paths. If only one possibility, will autocomplete. If many possibilities, will find

        Args:
            a_path_file (str): path to autocomplete

        Returns:
            str: autocompleted path
        """        
        paths=self.get_possible_path_list(a_path_file)
        options_list=[]
        if len(paths)==1:
            node_list=self.tree_manager.get_nodes_by_attribute("path",paths[0])
            if node_list and node_list[0].i_am in ("dir","map"):
                return node_list[0].path + os.sep
            elif node_list and node_list[0].i_am=="file":
                return node_list[0].path

        for path in paths:
            _,fn=self._get_path_in_tree_format(path)
            if fn:
                options_list.append(fn)
        filling=AC.autocomplete_from_list(a_path_file, options_list, os.sep)
        return a_path_file+filling
    
    def list_items_in_path(self,path):
        """returns directories and files in path"""
        try:
            node_list = self._get_nodes_with_path(path)
            return [node.path for node in node_list]
        except:
            pass
        return []
    
    def path_to_list(self, path):
        """Converts a path string in a list (does not include mountpoint)
            Args
            path : str
            path to make list

            Returns
            list[str]
            path as list separated
        """
        return FM.path_to_list(path)
        
    def get_valid_path_from_text(self, txt):
        """Returns a valid path from the user text

        Args:
            txt (str): user string

        Returns:
            str: last valid path within string
        """
        mount=""
        path_nm=""
        try:
            node_list = self._get_nodes_with_path(txt)
            path=FM.extract_path(txt)
            if not node_list:
                node_list = self._get_nodes_with_path(path)
            if not node_list:
                return "", mount, path_nm
            # databases are before maps so selecting last is better than first
            # maps have mount, databases not
            mount=node_list[-1].mount
            path_nm=node_list[-1].itempath
            
            return path, mount, path_nm 
        except:
            pass
        return "", mount, path_nm
    
    def get_autocomplete_data(self, path):

        completed = self.autocomplete_path(path)
        options = self.get_options_list(path)
        matches = self.get_possible_path_list(path)

        return completed, options, matches

    
    
    
    
    

