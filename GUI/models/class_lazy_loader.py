import os
from typing import Callable, Any
from controllers.class_filemap_cli_manager import FileMapCliManager,FileMapper,SQLiteDatabase,DataManage

from controllers.class_tree_node_manager import TreeNode,TreeManager
from PyQt6.QtGui import QIcon
from models.class_enums_definitions import (SelectionByTypeMode, 
                                            SelectionMode, 
                                            CheckBoxMode, 
                                            VisibilityMode)


class LazyLoaderProvider:
    """
    Base class.
    Override in descendants.
    """
    defaults = []
    locked = []
    hidden = []
    blank = []
    filtered_ids=set()
    tree_manager=None
    on_node_loaded: Callable | None = None
    on_node_already_loaded: Callable | None = None

    selectionbytypemode=SelectionByTypeMode.ANY
    selectionmode=SelectionMode.MULTI
    checkboxmode=CheckBoxMode.CHECKBOX
    visibilitymode=VisibilityMode.VISIBLE

    def _is_hidden(self, node: TreeNode):
        return (node.id in self.hidden)
    
    def _is_filtered(self, node: TreeNode):
        return (node.id in self.filtered_ids)

    def set_on_node_loaded(self, callback: Callable):
        self.on_node_loaded = callback

    def notify_node_loaded(self, node: TreeNode):
        if self.on_node_loaded:
            self.on_node_loaded(node)
    
    def set_on_node_already_loaded(self, callback: Callable):
        self.on_node_already_loaded = callback

    def notify_node_already_loaded(self, node: TreeNode):
        if self.on_node_already_loaded:
            self.on_node_already_loaded(node)
    
    def set_selectionbytypemode(self,selectionbytypemode:SelectionByTypeMode):
        self.selectionbytypemode=selectionbytypemode
    
    def set_selectionmode(self,selectionmode:SelectionMode):
        self.selectionmode=selectionmode
    
    def set_checkboxmode(self,checkboxmode:CheckBoxMode):
        self.checkboxmode=checkboxmode
    
    def set_visibilitymode(self,visibilitymode:VisibilityMode):
        self.visibilitymode=visibilitymode
    
    def set_defaults(self,default_list:list):
        self.defaults=default_list
    
    def set_hidden(self,hidden_list:list):
        self.hidden=hidden_list
    
    def set_filtered(self,filtered_list:list):
        self.filtered_ids=set(filtered_list)
    
    def set_blank(self,blank_list:list):
        self.blank=blank_list
    
    def set_locked(self,locked_list:list):
        self.locked=locked_list
    
    def set_tree_manager(self,tree_manager:TreeManager):
        self.tree_manager=tree_manager

    def lazy_loader(self,node:TreeNode):
        return

class DatabaseLazyLoader(LazyLoaderProvider):
    """
    Database explorer 
    Default 
    """
    def set_filemap(self,fmap):        
        if isinstance(fmap,FileMapCliManager):
            self.fmap = fmap
        else:
            self.fmap = None

    def lazy_loader(self, node: TreeNode):
        success, bl = self._load_children(node)
        if success is not True:
            return
        
        #set selectability of children
        for child in node.children:
            if not isinstance(child,TreeNode):
                continue
            if child.i_am == "dir":
                self._dir_selection(child)
            elif child.i_am == "file":
                self._file_selection(child)
            # Persist info of database and map    
            if node.db:
                child.db=node.db
            if node.map:
                child.map=node.map
            
            if child.expand is None: 
                child.expand = False

            if child.id in self.locked:
                child.locked = True
            else:
                child.locked = False

            # Set defaults
            if child.id in self.defaults:
                child.default = True    
            else:
                child.default = None # No defaults for lazy db explorer
            
            # Set if item is selected
            if child.default and child.selectable:
                child.selected = True
            else:
                child.selected = False

            child.level=len(bl)
        
        # Set selectability
        node.selectable = self._node_selectable(node)
        # mark loaded
        node.loaded = True
        self.notify_node_loaded(node)
    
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

    def _set_files_children_in_path(self, path, db_map_pair, fm: FileMapper,node: TreeNode):
        ext_path = path
    
        mount, serial = self.fmap.get_mount_serial_of_map(db_map_pair[0], db_map_pair[1])
        node.mount=mount
        node.serial=serial
        if not mount:
            return 0
        # Remove mount to find path in filepath
        if mount in ["/", "\\", os.sep]:
            ext_path = ext_path[1:]
        else:
            ext_path=self.fmap.fm.remove_mount_from_path(mount,ext_path,remove_start_separator=True)
        
        # node.itempath = ext_path # path without / in the end
        # remove end separator for itempath
        itempath = ext_path
        if ext_path and ext_path[-1] in ["/", "\\", os.sep] and len(ext_path)>1:
            itempath = ext_path[:-1]
        node.itempath=self._normalize_itempath(itempath)

        # print(f"File Set {node.name} -> {node.itempath}")
        a_map = db_map_pair[1]
        # ---------------------------
        # Direct files
        # ---------------------------
        #Here ext_path include / in the end and no / in start
        sep = "'" + os.sep + "'" 
        if os.sep == '/':
            rep = "char(92)"
        else:
            rep = "'/'" 
        where_files = (
            f"replace(filepath, {rep}, {sep}) = "
            + fm.db.quotes(ext_path if ext_path else os.sep)
        )
        # debug see comment after
        # data = fm.db.get_data_from_table(a_map, "*")
        data_files = fm.db.get_data_from_table(a_map, "*", where_files)
        if not data_files:            
            where1 = ("filepath = " + fm.db.quotes(ext_path))
            data_files = fm.db.get_data_from_table(a_map, "*", where1)
        
        if not data_files:
            return 0
        # field_list=fm.db.get_column_list_of_table(db_map_pair[1])
        # dm=DataManage(data_files,field_list)
        # df=dm.get_selected_df(fields_to_tab=None,sort_by=None,ascending=True)
        # for db_id,filename,size,filepath,info in zip(df['id'],df['filename'],df['size'],df['filepath'],data_files):

        # # field list in map
        # # id=0	dt_data_created'=1	'dt_data_modified'=2	'filepath'=3	'filename'=4	'md5'=5	'size'=6	
        # # 'dt_file_created'=7	'dt_file_accessed'=8	'dt_file_modified'=9
        
        fields = fm.db.get_column_list_of_table(a_map)
        count = 0
        for info in data_files:
            info_dict=fm.data_to_field_dict(fields,info)
            if not info_dict:
                continue
            db_id = info_dict["id"]
            filepath = info_dict["filepath"]
            filename = info_dict["filename"]
            size = info_dict["size"]

            ch_full_path=os.path.join(mount,filepath)
            ch_filepath=os.path.join(ch_full_path,filename)
            # set child
            ch_node=TreeNode(filename) #sets name
            ch_node.i_am ="file"
            ch_node.size = size
            ch_node.path=ch_full_path
            i_exist=(os.path.exists(ch_filepath) and 
                     self.fmap.is_mount_serial_active(mount,serial))
            ch_node.i_exist=i_exist
            ch_node.db_id=db_id
            ch_node.db=node.db
            ch_node.map=node.map
            ch_node.info=info
            ch_node.loaded=True
            ch_node.mount=mount
            ch_node.serial=serial
            ch_node.quantity=1
            ch_node.num_files=1
            ch_node.num_dirs=0
            ch_node.itempath=self._normalize_itempath(filepath)
            # print(f"ch_node File Set {ch_node.name} -> {ch_node.itempath}")
            #----------------
            node.add_child(ch_node)
            count += 1
        return count
    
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
        # if path[-1] in ["/", "\\", os.sep]:
        #     return path[:-1] #remove / in the end
        # else:
        #     return path
        

    def _set_dir_children_in_path(self, path, db_map_pair, fm: FileMapper,node: TreeNode):
        ext_path = self.fmap.fm.fix_separator_in_path(path,add_sep_start=True) 
        mount, serial = self.fmap.get_mount_serial_of_map(db_map_pair[0], db_map_pair[1])
        if not mount:
            return 0
        node.mount=mount
        node.serial=serial
        # Remove mount to find path in filepath
        if mount in ["/", "\\", os.sep]:
            ext_path = ext_path[1:]
        else:
            ext_path=self.fmap.fm.remove_mount_from_path(mount,ext_path,remove_start_separator=True)
        # For directory search add end separator
        if ext_path and not ext_path.endswith(os.sep):
            ext_path += os.sep
        node.itempath=self._normalize_itempath(ext_path)
        # print(f"Dir Set {node.name} -> {node.itempath}")
        a_map = db_map_pair[1]
        # ---------------------------
        # Direct directories
        # ---------------------------
        sep = "'" + os.sep + "'" 
        if os.sep == '/':
            rep = "char(92)"
        else:
            rep = "'/'" 
        where_dirs = (
            f"replace(filepath, {rep}, {sep}) LIKE "
            + fm.db.quotes(ext_path + "%")
        )

        relative_expr = (
            f"substr("
            f"replace(filepath, {rep}, {sep}), "
            f"{len(ext_path) + 1}"
            f")"
        )

        dirname_expr = (
            "CASE "
            "WHEN instr(" + relative_expr + f", {sep}) > 0 "
            "THEN substr(" + relative_expr + ", 1, instr(" + relative_expr + f", {sep}) - 1) "
            "ELSE " + relative_expr + " "
            "END"
        )
        # debug see comment after
        data = fm.db.get_data_from_table(a_map, "*")
        data_dirs = fm.db.get_data_from_table(a_map,f"DISTINCT {dirname_expr}", where_dirs)
        if not data_dirs:
            return 0
        count=0
        for path_part_tup in data_dirs:
            dirname=path_part_tup[0]
            if not dirname:
                continue
            db_id = None
            filepath = os.path.join(ext_path,dirname)
            size = self._get_dir_size_sql(a_map,fm,filepath)
            num_files = self._get_dir_quantity_sql(a_map,fm,filepath)
    
            ch_full_path=os.path.join(mount,filepath)
            
            # set child
            ch_node=TreeNode(dirname) #sets name
            ch_node.i_am ="dir"
            ch_node.size = size
            ch_node.path=ch_full_path
            i_exist=(os.path.exists(ch_full_path) and 
                     self.fmap.is_mount_serial_active(mount,serial))
            ch_node.i_exist=i_exist
            ch_node.db_id=db_id
            ch_node.db=node.db
            ch_node.map=node.map
            ch_node.info=None
            ch_node.loaded=False
            ch_node.mount=mount
            ch_node.serial=serial
            ch_node.quantity=num_files
            ch_node.num_files=num_files
            ch_node.num_dirs=0
            ch_node.itempath=self._normalize_itempath(filepath)
            # print(f"ch_node Dir Set {ch_node.name} -> {ch_node.itempath}")
            #-------------------------
            count+=1
            node.add_child(ch_node)
        return count
    
    def _get_dir_size_sql(self, a_map, fm:FileMapper,ext_path):
        # For directory search add end separator
        if ext_path and not ext_path.endswith(os.sep):
            ext_path += os.sep
        sep = "'" + os.sep + "'" 
        if os.sep == '/':
            rep = "char(92)"
        else:
            rep = "'/'" 
        where_dirs = (
            f"replace(filepath, {rep}, {sep}) LIKE "
            + fm.db.quotes(ext_path + "%")
        )
        data_size = fm.db.get_data_from_table(
            a_map,
            "SUM(size)",
            where_dirs
        )

        size = data_size[0][0] if data_size and data_size[0][0] is not None else 0
        return size
    
    def _get_dir_quantity_sql(self, a_map, fm:FileMapper,ext_path):
        # For directory search add end separator
        if ext_path and not ext_path.endswith(os.sep):
            ext_path += os.sep
        sep = "'" + os.sep + "'" 
        if os.sep == '/':
            rep = "char(92)"
        else:
            rep = "'/'" 
        where_dirs = (
            f"replace(filepath, {rep} , {sep}) LIKE "
            + fm.db.quotes(ext_path + "%")
        )
        data_quant = fm.db.get_data_from_table(
            a_map,
            "COUNT(*)",
            where_dirs
        )
        quant = data_quant[0][0] if data_quant and data_quant[0][0] is not None else 0
        return quant

    def _load_children(self, node: TreeNode):
        try:
            bl = node.get_bloodline()
            db_map_pair = self._get_db_map_pair(node)
            if not db_map_pair:
                return None, None
            fm = self._get_fm(node)
            if not fm:
                return None, None
            # Already loaded
            if node.loaded:
                # If returning True -> makes all validation again
                self.notify_node_already_loaded(node)
                return False, bl

            if not node.path and node.i_am not in ("database", "root"):
                # set a path if lacking one
                path = os.path.join(*[n.name for n in bl[1:]])
                if os.path.exists(path):
                    node.i_exist = True
                node.path = path

            # Directories first, then files ;)
            count_dirs=self._set_dir_children_in_path(
                node.path, db_map_pair, fm, node)

            count_files=self._set_files_children_in_path(
                node.path, db_map_pair, fm, node)
            
            node.num_files=count_files
            node.num_dirs=count_dirs
            node.quantity=count_files+count_dirs

            return True, bl
        except Exception:
            return False, None


    def _node_selectable(self,node:TreeNode):
        if self.checkboxmode == CheckBoxMode.NO_CHECKBOX:
            return False
        
        if self.selectionbytypemode == SelectionByTypeMode.ANY:
            return True
        
        if node.i_am == "file":
            if self.selectionbytypemode in (
                    SelectionByTypeMode.DIRS_ONLY,
                    ) :
                return False
            else:
                return True
        if node.i_am in ("dir","folder"):
            if self.selectionbytypemode in (
                    SelectionByTypeMode.FILES_ONLY,
                    ) :
                return False
            else:
                return True
            
        if node.i_am not in ("dir","folder","file"):
            if self.selectionbytypemode in (
                    SelectionByTypeMode.FILES_DIRS_ONLY,
                    ) :
                return False
            else:
                return True
        
        # if node.i_am =="map":
        #     if self.selectionbytypemode ==  SelectionByTypeMode.MAP:
        #         return True
        
        # if node.i_am =="root":
        #     if self.selectionbytypemode ==  SelectionByTypeMode.ROOT:
        #         return True
            
        return True

    def _dir_selection(self,child:TreeNode):
        child.i_am = "dir"
        child.selectable = self._node_selectable(child)
        # Hidden or blank
        # True -> will appear disabled, None -> will appear the space blank,
        child.filtered =  self._is_filtered(child)
        if self._is_hidden(child):
            child.hidden = True
        elif child.id in self.blank:
            child.hidden = True # Don't blank folders
        else:
            child.hidden = False
    
    def _file_selection(self,child:TreeNode):
        child.i_am = "file"
        child.selectable = self._node_selectable(child)
        # Hidden or blank
        # True -> will appear disabled, None -> will appear the space blank,
        child.filtered =  self._is_filtered(child)
        if self._is_hidden(child):
            child.hidden = True
        elif child.id in self.blank:
            child.hidden = None
        else:
            child.hidden = False
    
    #-----------------------------------------------------------------
    # # filestructure functions
    #-----------------------------------------------------------------
    # use with 
    # # self.fmap.fm.path_to_file_structure_dict() # for file_structure
    # # self.fmap.fm.merge_file_structure_lists
    # or filestructurer
    
    # def _get_structure_node(self, structure, path):
    #     path_list = self.fmap.fm.path_to_list(path)
    #     current = structure
    #     for part in path_list:
    #         if isinstance(current, dict):
    #             if part not in current:
    #                 return None
    #             current = current[part]
    #         elif isinstance(current, list):
    #             found = False
    #             for item in current:
    #                 if isinstance(item, dict) and part in item:
    #                     current = item[part]
    #                     found = True
    #                     break
    #             if not found:
    #                 return None
    #         else:
    #             return None
    #     return current
    
    # def _get_structure_children(self, contents):
    #     entries = []
    #     if not isinstance(contents, list):
    #         return entries
    #     for item in contents:
    #         if isinstance(item, (str|tuple)):
    #             # File
    #             entries.append((item, "file"))

    #         elif isinstance(item, dict):
    #             # Directory
    #             for name in item:
    #                 entries.append((name, "dir"))

    #     return entries
        

class ActiveFELazyLoader(LazyLoaderProvider):
    """
    File explorer 
    Default 
    """
    def set_filemap(self,fmap):        
        if isinstance(fmap,FileMapCliManager):
            self.fmap = fmap
        else:
            self.fmap = None

    def lazy_loader(self,node:TreeNode):
        entries, bl =self._load_entries(node)
        if not isinstance(entries, list):
            return
        
        #Add children
        count_files=0
        count_dirs=0
        for entry in entries:
            full = os.path.join(node.path, entry)
            child = TreeNode(entry)
            child.path = full
            child.mount = node.mount
            child.serial = node.serial
            if os.path.isdir(full):
                self._dir_selection(child)
                count_dirs += 1
            else:
                self._file_selection(child)
                count_files += 1
                if self.fmap:
                    child.num_files=1
                    child.num_dirs=0
                    child.quantity=1
            
            if self.fmap:
                if child.i_am == "dir":
                    ext_path=child.path
                else:
                    ext_path=node.path
                # Remove mount to find path in filepath
                if node.mount in ["/", "\\", os.sep]:
                    ext_path = ext_path[1:]
                else:
                    ext_path=self.fmap.fm.remove_mount_from_path(node.mount,ext_path,remove_start_separator=True)
                
                child.itempath=self._normalize_itempath(ext_path)
                # print(f"Child {child.i_am} Set {node.name} -> {node.itempath}")
            
            #child.expand = False

            if child.id in self.locked:
                child.locked = True
            else:
                child.locked = False
            
            child.info = None

            if child.i_am == "file":
                try:
                    child.size = os.path.getsize(full)
                except:
                    child.size = -1
            else:
                child.size = 0

            # Set defaults
            if child.id in self.defaults:
                child.default = True    
            else:
                child.default = None # No defaults for default explorer
            
            # Set if item is selected
            if child.default and child.selectable:
                child.selected = True
            else:
                child.selected = False

            child.level=len(bl)
            if child.i_am == "file":
                child.loaded=True
            elif child.i_am == "dir":
                child.loaded=False
            
            child.i_exist=os.path.exists(child.path)
            # add child node
            node.add_child(child)
        
        # Set selectability
        node.selectable = self._node_selectable(node)
        # mark loaded
        node.loaded = True
        node.i_exist=os.path.exists(node.path)
        
        node.num_files=count_files
        node.num_dirs=count_dirs
        node.quantity=count_files+count_dirs
        self.notify_node_loaded(node)
    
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
        # if path[-1] in ["/", "\\", os.sep]:
        #     return path[:-1] #remove / in the end
        # else:
        #     return path

    def _load_entries(self,node:TreeNode):
        try:
            bl=node.get_bloodline()
            if node.loaded:
                self.notify_node_already_loaded(node)
            if not node.path:
                path = os.path.join(*[n.name for n in bl[1:]])
                if os.path.exists(path):
                    node.path=path
                else:
                    return None, None
            
            entries = os.listdir(node.path)
            if not node.mount and len(bl)>1:
                node.mount = bl[1].name    
            if not node.serial and self.fmap:
                devices=self.fmap.device_monitor.devices
                serial = ""
                for device in devices:
                    if device[0] == node.mount:
                        serial = device[1]
                        break 
                node.serial = serial
            return entries, bl
        except Exception as eee:
            node.loaded=True
            node.itempath=f"Error:{eee}"
            node.name=f"{node.path} Error:{eee}"
            node.locked=True
            self.locked.append(node.id)
            pass
        return None, None

    def _node_selectable(self,node:TreeNode):
        if self.checkboxmode == CheckBoxMode.NO_CHECKBOX:
            return False
        
        if self.selectionbytypemode == SelectionByTypeMode.ANY:
            return True
        
        if node.i_am == "file":
            if self.selectionbytypemode in (
                    SelectionByTypeMode.DIRS_ONLY,
                    ) :
                return False
            else:
                return True
        if node.i_am in ("dir","folder"):
            if self.selectionbytypemode in (
                    SelectionByTypeMode.FILES_ONLY,
                    ) :
                return False
            else:
                return True
            
        if node.i_am not in ("dir","folder","file"):
            if self.selectionbytypemode in (
                    SelectionByTypeMode.FILES_DIRS_ONLY,
                    ) :
                return False
            else:
                return True
        
        # if node.i_am =="map":
        #     if self.selectionbytypemode ==  SelectionByTypeMode.MAP:
        #         return True
        
        # if node.i_am =="root":
        #     if self.selectionbytypemode ==  SelectionByTypeMode.ROOT:
        #         return True
            
        return True

    def _dir_selection(self,child:TreeNode):
        child.i_am = "dir"
        child.selectable = self._node_selectable(child)
        # Hidden or blank
        # True -> will appear disabled, None -> will appear the space blank,
        child.filtered =  self._is_filtered(child)
        if self._is_hidden(child):
            child.hidden = True
        elif child.id in self.blank:
            child.hidden = True # Don't blank folders
        else:
            child.hidden = False
    
    def _file_selection(self,child:TreeNode):
        child.i_am = "file"
        child.selectable = self._node_selectable(child)
        # Hidden or blank
        # True -> will appear disabled, None -> will appear the space blank,
        child.filtered =  self._is_filtered(child)
        if self._is_hidden(child):
            child.hidden = True
        elif child.id in self.blank:
            child.hidden = None
        else:
            child.hidden = False
        

from controllers.class_database_manager import DatabaseInfo

class RepeatedLazyLoader(LazyLoaderProvider):
    """
    Database explorer 
    For repeated md5
    """
    def set_filemap(self,fmap):        
        if isinstance(fmap,FileMapCliManager):
            self.fmap = fmap
        else:
            self.fmap = None
    
    def set_db_map_pair_list(self,db_map_pair_list):        
        if isinstance(db_map_pair_list,list):
            self.db_map_pair_list = db_map_pair_list
        else:
            self.db_map_pair_list = []

        self.map_dbmap_pairs={}
        for db_map_index, db_map_pair in enumerate(self.db_map_pair_list):
            self.map_dbmap_pairs[db_map_index]=db_map_pair
    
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
    
    def _check_valid_map_pairs(self):
        valid_db_map_pairs={}
        db_info_list = self._get_selected_dbs()
        for idx,(a_db,a_map) in enumerate(self.db_map_pair_list):
            valid_db = False
            for db in db_info_list:
                if a_db == str(db.database_filepath):
                    valid_db = True
                    valid_map=False
                    maps_list = self._get_selected_maps_from_db_pair(db)
                    if a_map in maps_list:
                        valid_map=True
                    break            
            valid_db_map_pairs[idx] = valid_map and valid_db
        return valid_db_map_pairs  

    def lazy_loader(self, node: TreeNode):
        success, bl = self._load_children(node)
        if success is not True:
            return
        
        #set selectability of children
        for child in node.children:
            if not isinstance(child,TreeNode):
                continue
            if child.i_am == "dir":
                self._dir_selection(child)
            elif child.i_am == "file":
                self._file_selection(child)
            # Persist info of database and map    
            if node.db:
                child.db=node.db
            if node.map:
                child.map=node.map
            
            if child.expand is None: 
                child.expand = False

            if child.id in self.locked:
                child.locked = True
            else:
                child.locked = False

            # Set defaults
            if child.id in self.defaults:
                child.default = True    
            else:
                child.default = None # No defaults for lazy db explorer
            
            # Set if item is selected
            if child.default and child.selectable:
                child.selected = True
            else:
                child.selected = False

            child.level=len(bl)
        
        # Set selectability
        node.selectable = self._node_selectable(node)
        # mark loaded
        node.loaded = True
        self.notify_node_loaded(node)

    def _set_files_children_in_md5(self, db_map_pair, fm: FileMapper,node: TreeNode,id_lists:list):
        mount, serial = self.fmap.get_mount_serial_of_map(db_map_pair[0], db_map_pair[1])
        ext_path = mount
        if not mount:
            return 0
        # Remove mount to find path in filepath
        if mount in ["/", "\\", os.sep]:
            ext_path = ext_path[1:]
        else:
            ext_path=self.fmap.fm.remove_mount_from_path(mount,ext_path,remove_start_separator=True)
        
        a_map = db_map_pair[1]
        what="*"
        data_files = self.fmap.ba.get_data_from_id_list_batched(db_map_pair,id_lists,what)
        
        if not data_files:
            return 0
        
        # # field list in map
        # # id=0	dt_data_created'=1	'dt_data_modified'=2	'filepath'=3	'filename'=4	'md5'=5	'size'=6	
        # # 'dt_file_created'=7	'dt_file_accessed'=8	'dt_file_modified'=9
        
        fields = fm.db.get_column_list_of_table(a_map)
        count = 0
        for info in data_files:
            info_dict=fm.data_to_field_dict(fields,info)
            if not info_dict:
                continue
            db_id = info_dict["id"]
            filepath = info_dict["filepath"]
            filename = info_dict["filename"]
            size = info_dict["size"]

            ch_full_path=os.path.join(mount,filepath)
            ch_filepath=os.path.join(ch_full_path,filename)
            # set child
            ch_node=TreeNode(f"{filename}") # @ {ch_full_path}") #sets name
            ch_node.i_am ="file"
            ch_node.size = size
            ch_node.path=ch_full_path
            i_exist=(os.path.exists(ch_filepath) and 
                     self.fmap.is_mount_serial_active(mount,serial))
            ch_node.i_exist=i_exist
            ch_node.db_id=db_id
            ch_node.db = db_map_pair[0]
            ch_node.map = db_map_pair[1]
            ch_node.info=info
            ch_node.loaded=True
            ch_node.mount=mount
            ch_node.serial=serial
            ch_node.quantity=1
            ch_node.num_files=1
            ch_node.num_dirs=0
            ch_node.itempath=self._normalize_itempath(filepath)
            # print(f"ch_node File Set {ch_node.name} -> {ch_node.itempath}")
            #----------------
            node.add_child(ch_node)
            count += 1
        return count
    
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

    def _load_children(self, node: TreeNode):
        try:
            bl = node.get_bloodline()
            # Already loaded
            if node.loaded:
                # If returning True -> makes all validation again
                self.notify_node_already_loaded(node)
                return False, bl
            if node.i_am != "md5":
                return None, None
            rep_list = node.info
            if not isinstance(rep_list,list):
                return None, None
            valid_map_pairs = self._check_valid_map_pairs()
            org_ids={}
            for (db_map_index,id_in_db) in rep_list:

                id_list_same_db:list = org_ids.get(db_map_index,[])
                id_list_same_db.append(id_in_db)
                org_ids.update({db_map_index:id_list_same_db.copy()})
                
            count_files_dict={}
            for db_map_index,id_lists in org_ids.items():
                db_map_pair=self.map_dbmap_pairs[db_map_index]
                if not valid_map_pairs[db_map_index]:
                    continue
                fm = self.fmap.cma.get_file_map(db_map_pair[0]) 
                if not fm:
                    continue
                count_files_dict[db_map_index] = self._set_files_children_in_md5(db_map_pair,fm,node,id_lists)
                
                
            if not node.path and node.i_am not in ("database", "root", "md5"):
                # set a path if lacking one
                path = os.path.join(*[n.name for n in bl[1:]])
                if os.path.exists(path):
                    node.i_exist = True
                node.path = path

            
            count_files = sum(count_files_dict.values())
            node.num_files=count_files
            node.num_dirs=0
            node.quantity=count_files+0

            return True, bl
        except Exception:
            return False, None


    def _node_selectable(self,node:TreeNode):
        if self.checkboxmode == CheckBoxMode.NO_CHECKBOX:
            return False
        
        if self.selectionbytypemode == SelectionByTypeMode.ANY:
            return True
        
        if node.i_am == "file":
            if self.selectionbytypemode in (
                    SelectionByTypeMode.DIRS_ONLY,
                    ) :
                return False
            else:
                return True
        if node.i_am in ("dir","folder"):
            if self.selectionbytypemode in (
                    SelectionByTypeMode.FILES_ONLY,
                    ) :
                return False
            else:
                return True
            
        if node.i_am not in ("dir","folder","file"):
            if self.selectionbytypemode in (
                    SelectionByTypeMode.FILES_DIRS_ONLY,
                    ) :
                return False
            else:
                return True
        
        if node.i_am =="md5":
            return False
        
        # if node.i_am =="root":
        #     if self.selectionbytypemode ==  SelectionByTypeMode.ROOT:
        #         return True
            
        return True

    def _dir_selection(self,child:TreeNode):
        child.i_am = "dir"
        child.selectable = self._node_selectable(child)
        # Hidden or blank
        # True -> will appear disabled, None -> will appear the space blank,
        child.filtered =  self._is_filtered(child)
        if self._is_hidden(child):
            child.hidden = True
        elif child.id in self.blank:
            child.hidden = True # Don't blank folders
        else:
            child.hidden = False
    
    def _file_selection(self,child:TreeNode):
        child.i_am = "file"
        child.selectable = self._node_selectable(child)
        # Hidden or blank
        # True -> will appear disabled, None -> will appear the space blank,
        child.filtered =  self._is_filtered(child)
        if self._is_hidden(child):
            child.hidden = True
        elif child.id in self.blank:
            child.hidden = None
        else:
            child.hidden = False
    
