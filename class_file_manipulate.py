########################
# F.garcia
# creation: 03.02.2025
########################
import os
import re
import sys
import glob as gb
from datetime import datetime
import shutil
import psutil
import json
import numpy as np
from rich.progress import Progress
import tempfile

ALLOWED_CHARS = 'áéíóúüöäÜÖÄÁÉÍÓÚçÇabcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_ -'

class FileManipulate:
    def __init__(self):
        self.file = None

    @staticmethod
    def remove_mount_from_path(
        mount: str,
        path: str,
        remove_start_separator: bool = False
    ) -> str:
        """Removes a mount point from the beginning of a path.

        Args:
            mount: Mount point.
            path: Path containing the mount point.
            remove_start_separator: Remove the separator immediately
                following the mount point.

        Returns:
            The path with the mount point removed.
        """
        if not path:
            return path
        path = os.path.normpath(path)
        mount = os.path.normpath(mount)
        if not mount:
            relative = path
        elif path == mount:
            relative = ""
        elif path.startswith(mount + "/"):
            relative = path[len(mount):]
        elif path.startswith(mount + "\\"):
            relative = path[len(mount):]
        elif path.startswith(mount + os.sep):
            relative = path[len(mount):]
        elif ":" in mount and mount in path:
            relative = path[len(mount):]
        else:
            relative = path

        if remove_start_separator and relative:
            if relative[0] in ("\\", "/", os.sep):
                relative = relative[1:]
        return relative
    
    @staticmethod
    def get_common_path(path_list: list[str]) -> str:
        """Returns the deepest common path shared by all paths."""
        paths = []
        for path in path_list:
            if not path:
                continue
            path = os.path.normpath(path)
            if path:
                paths.append(path)
        if not paths:
            return ""
        try:
            return os.path.commonpath(paths)
        except (ValueError, TypeError):
            return ""

    @staticmethod
    def get_temp_directory_path(suffix: str | None = None,
                            prefix: str | None = None,
                            dir: tempfile.TemporaryDirectory | None = None) -> str:
        """Get Makes and returs a Temporary path
        """
        temp_dir = tempfile.mkdtemp(prefix=prefix,suffix=suffix,dir=dir)
        return temp_dir
        
    @staticmethod
    def normalize_path(path:str)->str:
        """Normalize path
        """
        return os.path.normpath(path)

    @staticmethod
    def path_to_file_structure_dict(path:str,file_tup,set_list:bool=False):
        """Converts a path string in filepath of a map into a file structure dictionary

        Args:
            path (str): _description_
            file_tup (any): file contents
            set_list(bool,optional) Set true for replacing the whole file list, and not only the list content.
                Defaults to False
        Returns:
            dict: Example: path='/path1/path2/path3'
                        file_tup='file.txt'
            returns             
            {'path1': [{'path2': [{'path3': ['file.txt']}]}]}
        """
        if path.endswith((os.sep,'/',"\\")) and len(path)>1:
            path=path[:-1]
        path_split=os.path.split(path)
        while len(path_split)==2 and path_split[1]!='':
            if isinstance(file_tup,list) and set_list:
                f_s={path_split[1]:file_tup}
            else:    
                f_s={path_split[1]:[file_tup]}
            file_tup=f_s
            path_split=os.path.split(path_split[0])
        return file_tup
    
    @staticmethod
    def path_to_list(path:str)->list[str]:
        """Converts a path string in a list 

        Args:
            path (str): path to make list
            
        Returns:
            list[str]: path as list separated 
        """
        if path.endswith((os.sep,'/',"\\")):
            path=path[:-1]
        path_split=os.path.split(path)
        path_list=[]
        while len(path_split)==2 and path_split[1]!='':
            path_list.append(path_split[1])
            path_split=os.path.split(path_split[0])
        if len(path_list)==0:
            return [path]
        path_list.reverse()
        return path_list

    def merge_file_structure_lists(self,list1:list,list2:list)->list:
        """Merges two file structure lists. will not check for repeated items, will just add them.
        If dictionaries in contents, will merge the dictionaries. 
        Args:
            list1 (list): list
            list2 (list): second list

        Returns:
            list: merged list
        """
        num_dicts1=0
        merged_list=[]
        dict_list=[]
        for item1 in list1:
            if isinstance(item1, dict):
                num_dicts1=num_dicts1+1
                dict_list.append(item1)
            else:
                merged_list.append(item1)
        num_dicts2=0
        for item2 in list2:
            if isinstance(item2, dict):
                num_dicts2=num_dicts2+1
                dict_list.append(item2)
            else:
                merged_list.append(item2)
        if len(dict_list)==0:
            return merged_list
        elif len(dict_list)==1:
            return dict_list+merged_list
        else:
            while len(dict_list)>0:
                dict1=dict_list.pop(0)
                has_merged=False
                for iii,dict2 in enumerate(dict_list):
                    m_d=self.merge_file_structure_dicts(dict1,dict2) # returs a list
                    if len(m_d)==1:
                        has_merged=True
                        break
                if has_merged:
                    dict_list.pop(iii)
                    merged_list=m_d+merged_list
                else:
                    merged_list=[dict1]+merged_list #self.merge_file_structure_lists(m_d,merged_list)
        return merged_list

    def merge_file_structure_dicts(self,dict1:dict, dict2:dict)->list:
        """Merges two dictionaries when keys are shared.

        Args:
            dict1 (dict): file structure dictionary
            dict2 (dict): second file structure dictionary

        Returns:
            list: list containing one merged dictionary or 2 different dictionaries.
        """
        merged_dict = {}
        if not isinstance(dict1,dict) or not isinstance(dict2,dict):
            return []
        a_set=set(list(dict1.keys()) + list(dict2.keys()))
        if len(a_set)==2:
            return [dict1,dict2]
        if len(a_set)==1:
            merged_list=[]
            for key in a_set:
                merged_list=merged_list+self.merge_file_structure_lists(dict1[key],dict2[key])
                merged_dict.update({key:merged_list})
            return [merged_dict]   
        return []

    def split_filepath_and_mountpoint(self, path):
        """
        Separates the mountpoint/device from the remaining path.

        Returns:
            list: [mountpoint_or_device, path_without_mountpoint]

        If no match is found:
            ['', original_path]
        """
        path = os.path.normpath(path)
        dev_mount = self.get_mounted_disks()
        matches = []
        for device, mountpoint in dev_mount:
            device = str(device)
            mountpoint = str(mountpoint)
            candidates = [
                device,
                device.upper(),
                device.lower(),
                mountpoint
            ]
            for candidate in set(candidates):
                if not candidate:
                    continue
                if path == candidate or path.startswith(candidate.rstrip("/") + "/"):
                    matches.append(candidate)
        if not matches:
            return ['', path]
        # Prefer the longest matching path
        mount = max(matches, key=len)
        remaining_path = path[len(mount):]
        return [mount, remaining_path]
    
    def copy_file(self,file_path, new_file_path):
        """copy a file using shutil.copy2 to preserve metadata

        Args:
            file_path (str): path and file origin
            new_file_path (str): path and file destination

        Returns:
            bool: True if moved
        """
        try:
            if os.path.exists(file_path):
                new_folder_path=self.extract_path(new_file_path,True)
                if not os.path.exists(new_folder_path):
                    os.makedirs(new_folder_path)    
                shutil.copy2(file_path, new_file_path) # Use copy2 to preserve metadata
                return True
        except Exception as eee:
            print(f"Could not copy file! {file_path} to {new_file_path}\nCopy Error: {eee}")
            return False

    def move_file(self,file_path, new_file_path):
        """Move file or rename.

        Args:
            file_path (str): path and file origin
            new_file_path (str): path and file destination

        Returns:
            bool: True if moved
        """
        if self.copy_file(file_path, new_file_path):
            # Remove the original file if it was copied
            return self.delete_file(file_path)
        return False
    
    def delete_file(self,file_path):
        """Delete file.

        Args:
            file_path (_type_): path and file origin

        Returns:
            bool: True if removed
        """
        try:
            os.remove(file_path)  
            return True
        except Exception as eee:
            print(f"Could not remove {file_path}\nDelete Error: {eee}")
        return False
    
    def copy_folder(self,src_path: str, dst_path: str, verbose=False) -> bool:
        """
        Recursively copies the contents of src_path to dst_path.
        Args:
            src_path (str): The source directory path.
            dst_path (str): The destination directory path.
        Returns:
            bool: True if all files and folders were copied
        """
            
        # Check if the source and destination paths exist
        if not os.path.exists(src_path):
            print(f"Source path '{src_path}' does not exist.")
            return False

        # Create parent directories in dst_path if they don't exist
        for dir_name, dirs, _ in os.walk(dst_path):
            dir_path = os.path.join(dir_name)
            while not os.path.exists(os.path.dirname(dir_path)):
                try:
                    os.makedirs(dir_path)
                except OSError as eee:
                    print(f"Error creating directory {dir_path}: {eee}")
                    return False
                
        all_copied=True
        for item in os.listdir(src_path):
            try:
                src_item = os.path.join(src_path, item)
                dst_item = os.path.join(dst_path, item)
                # If the current item is a file
                if os.path.isfile(src_item):
                    if verbose:
                        print(f"Copying {self.get_size_str_formatted(self.get_file_size(src_item))} .. {src_item}")
                    copy_result=self.copy_file(src_item, dst_item)  
                    if not copy_result:
                        print(f"{src_item} Not copied !!!")
                # If the current item is a directory
                elif os.path.isdir(src_item):
                    if verbose:
                        print(f"Copying Directory: {src_item}")
                    copy_result=self.copy_folder(src_item, dst_item, verbose)
                    if not copy_result:
                        print(f"Not copied items in folder {src_item}!!!")
                all_copied &= copy_result
            except Exception as eee:
                print(f"Error Coping folder {src_path}: {eee}")
                all_copied = False
        return all_copied
    
    def move_folder(self,src_path: str, dst_path: str,remove_empty=True) -> bool:
        """
        Recursively moves the contents of src_path to dst_path.

        Args:
            src_path (str): The source directory path.
            dst_path (str): The destination directory path.
        Returns:
            bool: True if all files and folders were copied
        """
        
        # Check if the source and destination paths exist
        if not os.path.exists(src_path):
            print(f"Source path '{src_path}' does not exist.")
            return False

        # Create parent directories in dst_path if they don't exist
        for dir_name, dirs, _ in os.walk(dst_path):
            dir_path = os.path.join(dir_name)
            while not os.path.exists(os.path.dirname(dir_path)):
                try:
                    os.makedirs(dir_path)
                except OSError as eee:
                    print(f"Error creating directory {dir_path}: {eee}")
                    return False
                
        all_moved=True
        for item in os.listdir(src_path):
            try:
                src_item = os.path.join(src_path, item)
                dst_item = os.path.join(dst_path, item)
                # If the current item is a file
                if os.path.isfile(src_item):
                    moved_result=self.move_file(src_item, dst_item)  
                    if not moved_result:
                        print(f"{src_item} Not copied !!!")  
                # If the current item is a directory
                elif os.path.isdir(src_item):
                    moved_result=self.move_folder(src_item, dst_item)
                    if not moved_result:
                        print(f"Not moved items in folder {src_item}!!!")
                    else:
                        self.remove_empty_folders(src_item)
                all_moved &= moved_result
            except Exception as eee:
                print(f"Error Moving folder {src_path}: {eee}")
                all_moved= False
        if all_moved and remove_empty:
            os.rmdir(src_path)  # Remove the empty folder        
        return all_moved
    
    def delete_folder_recursive(self,directory):
        """
        Recursively deletes all files and subdirectories in the given directory.
        
        Args:
            directory (str): The path of the directory to be deleted.
            
        Returns:
            bool: True if all items were successfully deleted, False otherwise.
        """

        try:
            # Iterate over each item in the directory
            for item in os.listdir(directory):
                item_path = os.path.join(directory, item)
                
                # If it's a file, delete it
                if os.path.isfile(item_path):
                    os.remove(item_path)
                    
                # If it's a folder, recursively call this function on it
                elif os.path.isdir(item_path):
                    if not self.delete_folder_recursive(item_path):  # Recursively check the subdirectory
                        return False
                    
            # After deleting all items in the directory and its subdirectories,
            # remove the empty directory itself.
            try:
                os.rmdir(directory)
            except OSError:  # If the directory is not empty, this will fail
                pass
            
            return True
        
        except FileNotFoundError:
            print(f"Directory '{directory}' does not exist.")
            return False

    def delete_files_folders(self,file_folder_list):
        """
        Recursively deletes all files and subdirectories in the given directory or any file given in the list.
        
        Args:
            file_folder_list (list): List of paths or files to be deleted.
            
        Returns:
            bool: True if all items were successfully deleted, False otherwise.
        """
        # Iterate over each item in the directory
        for iii,item_path in enumerate(file_folder_list):
            try:
                deleted_all=True
                if os.path.exists(item_path):
                    # If it's a file, delete it
                    if os.path.isfile(item_path):
                        os.remove(item_path)
                    # If it's a folder, recursively call this function on it
                    elif os.path.isdir(item_path):
                        result_del = self.delete_folder_recursive(item_path)  # Recursively check the subdirectory
                        if not result_del:
                            print(f"Not all files deleted on folder '{file_folder_list[iii]}'.")
                        deleted_all &= result_del
                else:
                    print(f"Item '{file_folder_list[iii]}' does nor exist.") 
            except Exception as eee:
                print(f"Issue deleting item '{file_folder_list[iii]}': {eee}.")       
        return deleted_all 

    @staticmethod
    def valid_characters_in_path(path: str) -> bool:
        """Check whether a path contains invalid filesystem characters."""

        if not path:
            return False

        # Reject control characters and filesystem-invalid characters.
        if re.search(r'[<>"|?*\x00-\x1f]', path):
            return False

        return True


    @staticmethod
    def valid_characters_in_filename(filename: str) -> bool:
        """Check whether a filename contains invalid filesystem characters."""

        if not filename:
            return False

        # Reject control characters and filesystem-invalid characters.
        if re.search(r'[<>:"|?*\x00-\x1f]', filename):
            return False

        return True
    
    @staticmethod
    def valid_filename(filename: str) -> str:
        """
        Remove characters that are invalid or problematic in filenames.

        Preserves Unicode characters, dots, spaces, underscores and hyphens.
        """
        filename = os.path.basename(filename)

        # Remove control characters and filesystem-invalid characters
        filename = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '', filename)

        # Windows does not allow trailing spaces or dots
        filename = filename.rstrip(' .')

        return filename
    
    def clean_filename(self, filename, allowed_chars=ALLOWED_CHARS):
        """Remove all undesired characters from a file name while preserving the file extension.

        Args:
            filename (str): The file name to be cleaned.
            allowed_chars (str): A string of allowed characters. Defaults to 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._ -'.

        Returns:
            str: The cleaned file name.
        """
        base =self.extract_filename(filename,False)
        baseext=self.extract_filename(filename,True)
        extension = baseext.replace(base,'')
        base = base.strip("¿?")
        cleaned_base = re.sub(f'[^{re.escape(allowed_chars)}]', '', base)
        return cleaned_base + extension
    
    @staticmethod
    def fix_path_separators(pathfile):
        """Splits the path file and rejoins it with separators of the os. 

        Args:
            pathfile (str): path or path/file

        Returns:
            str: path with os separators
        """
        # to fix the separators
        try:
            splitted_path=os.path.split(pathfile)
            end_path=''
            for iii,sss in enumerate(splitted_path):
                if iii==0:
                    end_path=sss
                else:
                    end_path=end_path+os.sep+sss
        except:
            return pathfile
        return end_path

    @staticmethod
    def get_file_list(directory,extension:str=None):
        """
        Returns a list of file names with .txt extension from the given directory.

        Args:
            directory (str): The path to the directory you want to search for txt files.

        Returns:
            list: A list of file names with extension.
        """

        # Check if the provided directory exists
        if not os.path.exists(directory):
            return None

        # Initialize an empty list to store the files
        list_files = []

        # Iterate over each item in the directory
        for filename in os.listdir(directory):
            # Check if the file has a .txt extension and is actually a file (not a dir)
            if extension and extension != "":
                if filename.endswith(extension) and os.path.isfile(os.path.join(directory, filename)):
                    # Add the full path of the file to the list
                    list_files.append(filename)
            else:
                if os.path.isfile(os.path.join(directory, filename)):
                    list_files.append(filename)

        return list_files


    @staticmethod
    def get_mounted_disks() ->list:
        """returns a list of mounted devices  and mountpoints. HDD partitions,CDs DVDs,USBs.

        Returns:
            list[tuple]: Lists of (device,mountpoint) for each device
        """
        disk_dm_list=[]
        for disk in psutil.disk_partitions(all=True):
            # print(f"Device: {disk.device}, Mount Point: {disk.mountpoint}")
            disk_dm_list.append((disk.device,disk.mountpoint))
        return disk_dm_list
    
    @staticmethod
    def get_modified_date(file_path):
        """Gets modified date in register

        Args:
            file_path (str): path to file

        Returns:
            datetime: time stamp 
        """
        try:
            dt = datetime.fromtimestamp(os.path.getmtime(file_path))
        except (ValueError,OSError,OverflowError):
            # datetime out of range 0== year =>10000
            dt = dt=datetime.fromisocalendar(3333,33,3)
        return dt

    @staticmethod
    def get_accessed_date(file_path):
        """Gets accessed date in register

        Args:
            file_path (str): path to file

        Returns:
            datetime: time stamp 
        """
        try:
            dt = datetime.fromtimestamp(os.path.getatime(file_path))
        except (ValueError,OSError,OverflowError):
            # datetime out of range 0== year =>10000
            dt = dt=datetime.fromisocalendar(3333,33,3)
        return dt

    @staticmethod
    def get_created_date(file_path):
        """Gets created date in register

        Args:
            file_path (str): path to file

        Returns:
            datetime: time stamp 
        """
        try:
            dt = datetime.fromtimestamp(os.path.getctime(file_path))
        except (ValueError,OSError,OverflowError):
            # datetime out of range 0== year =>10000
            dt = dt=datetime.fromisocalendar(3333,33,3)
        return dt

    @staticmethod
    def get_file_size(file_path):
        """Gets file size in bits.
            value/(1024*1024) -> Mb

        Args:
            file_path (str): path and filename

        Returns:
            int: value in bits, -1 if error
        """
        size=os.path.getsize(file_path)
        if size:
            return size
        return -1
    
    @staticmethod
    def get_string_justified(a_str,is_left,size):
        """Returns a string of size adding spaces to the left or right. If str size is bigger, returns the string"""
        l_str=len(a_str)
        if l_str>=size:
            return a_str
        elif is_left and l_str<size:
            return a_str+''.join(' ' for _ in range(size-l_str+1))	
        elif not is_left and l_str<size:
            return ''.join(' ' for _ in range(size-l_str+1))+a_str

    def save_dict_to_json(self,filename,info_dict):
        """Saves a json file returns if file was saved

        Args:
            a_filename (str, optional): file name with path.
        """
        #filename = os.path.join(path, fn)
        def object_hook(obj):
            if isinstance(obj, dict):
                return vars(obj) # {k: self.object_hook(v) for k, v in obj.items()}
            elif isinstance(obj, tuple):
                 return list(obj)
            elif isinstance(obj, (np.int_, np.intc, np.intp, np.int8,
                            np.int16, np.int32, np.int64, np.uint8,
                            np.uint16, np.uint32, np.uint64)):
                return int(obj)
            elif isinstance(obj, (np.float_, np.float16, np.float32, np.float64)):
                return float(obj)
            elif isinstance(obj, (np.complex_, np.complex64, np.complex128)):
                return {'real': obj.real, 'imag': obj.imag}

            elif isinstance(obj, (np.ndarray,)):
                return obj.tolist()

            elif isinstance(obj, (np.bool_)):
                return bool(obj)

            elif isinstance(obj, (np.void)): 
                return None

            return json.JSONEncoder.default(self, obj)
            
        try:
            # python dictionary with key value pairs
            # create json object from dictionary
            js = json.dumps(info_dict, default=object_hook) #vars)
            # open file for writing, "w"

            with open(filename, "w", encoding="utf-8") as fff:
                # write json object to file
                fff.write(js)
                # close file
                fff.close()
            return True
        except (PermissionError, FileExistsError, FileNotFoundError, TypeError) as e:
                    print(f"Json File: {filename} was NOT saved!!")
                    print(e)
        return False
    
    def load_dict_to_json(self, a_filename: str ):
        """Opens a json file and returns a dictionary

        Args:
            a_filename (str, optional): file name with path.
        """
        if a_filename is not None:
            try:
                if not os.path.exists(a_filename):
                    raise FileNotFoundError
                with open(a_filename, encoding="utf-8") as fff:
                    data = fff.read()
                # reconstructing the data as a dictionary
                fff.close()
                js_data = json.loads(data)
                return js_data
            except (PermissionError, FileExistsError, FileNotFoundError) as e:
                print("Json File: %s can not be opened", a_filename)
                print(e)
        return None
    
    def repair_list_tuple_in_file_structure(self,file_structure:dict,list_to_tuple=True)->dict:
        """ When file struct is imported from json files, load changes tuples into lists, this 
        routine turns back to tuples the lists. 

        Args:
            file_structure (dict): file structure to repair list to tuple
        Returns:
            dict: Corrected file structure
        """
        fs=file_structure #.copy()
        for key,value in fs.items():
            if list_to_tuple:
                if isinstance(value,list):
                    for pos,item in enumerate(value):
                        if isinstance(item,list):
                           file_structure[key][pos]=tuple(item) 
                        elif isinstance(item,tuple):
                            pass
                        elif isinstance(item,dict):
                            file_structure[key][pos]=self.repair_list_tuple_in_file_structure(item,list_to_tuple)
            else:
                if isinstance(value,tuple):
                    for pos,item in enumerate(value):
                        if isinstance(item,list):
                           pass 
                        elif isinstance(item,tuple):
                           file_structure[key][pos]=list(item)
                        elif isinstance(item,dict):
                            file_structure[key][pos]=self.repair_list_tuple_in_file_structure(item,list_to_tuple)
        return file_structure

    def get_size_str_formatted(self,file_size,o_size=11,is_left_justified=False):
        """
        Returns the size of a file in bytes, MB, GB, TB, etc.
        
        Parameters:
            file_path (str): The path to the file
        
        Returns:
            str: A string representing the file size with units (By, KB, MB, GB, TB)
        """
        if not file_size:
            return self.get_string_justified(str(None),is_left_justified,o_size)
        # import math
        if not isinstance(file_size, (int, float)):
            raise ValueError(f"Invalid file size input: {file_size}")
        if file_size < 0:
            return f'{file_size} ER'
        # Define a list of unit names and their corresponding sizes in bytes
        units = ["By", "kB", "MB", "GB", "TB"]
        sizes = [1, 1024, 1048576, 1073741824, 1099511627776]
        for iii in range(len(units) - 1, -1, -1):
            if file_size >= sizes[iii]:
                # Calculate the size with this unit
                size_with_unit = f"{file_size / sizes[iii]:.2f} {units[iii]}"
                return self.get_string_justified(size_with_unit,is_left_justified,o_size)
        # If no suitable unit is found, display the original value
        return self.get_string_justified(f"{file_size:.2f} By",is_left_justified,o_size)

    @staticmethod
    def extract_filename(filename: str, with_extension: bool = True) -> str:
        """
        Extracts the filename from a path.

        Args:
            filename (str): path+filename
            with_extension (bool): return filename including extension

        Returns:
            str: filename with or without extension
        """
        fn = os.path.basename(filename)          # "file.tar.gz"
        fnnoext, fext = os.path.splitext(fn)     # ("file.tar", ".gz")

        if with_extension:
            return fnnoext + fext                # "file.tar.gz"
        return fnnoext                           # "file.tar"
    
    @staticmethod
    def extract_path(filename: str, with_separator: bool = True) -> str:
        """
        Extracts the directory path from a full path+filename string.
        Args:
            filename (str): path+filename
            with_separator (bool): return filename including end separator

        Returns:
            str: path with or without end separator
        """
        # Normalize to absolute path
        abs_path = os.path.abspath(filename)

        # Get directory portion
        dir_path = os.path.dirname(abs_path)

        # Guarantee a string output
        if not dir_path:
            dir_path = ""

        # Add separator if requested
        if with_separator and dir_path:
            return dir_path + os.sep

        return dir_path

    def extract_extension(self,filename: str) -> str:
        """
        Returns the extension of a filename, including the dot.
        Example: ".txt", ".tar.gz" (only last extension)
        """
        w_ext=self.extract_filename(filename, with_extension = True)
        no_ext=self.extract_filename(filename, with_extension = False)
        if w_ext == no_ext:
            return ""
        return w_ext.replace(no_ext,"")
    
    def get_file_structure_from_active_path(self,src_path:str,item_name:str=None,file_structure:dict=None,full_path:bool=True,fcn_call=None,show_progress=False):
        """Gets a dictionary with a structure 
        {'item_name': [{'dir1': ['file1', ..., 'fileN']}, 
                    {'dir2': [{'dir3': ['file4']},'file1']}, 
                    ...
                    'file5', 'file6',... 'fileN']}
        Directories are dictionaries with content in a list. 
        A file is added as string, or tuple with properties

        Args:
            src_path (str): source path
            item_name (str, optional): Leave None to use src_path. Defaults to None.
            file_structure (dict, optional): Leave None or pass a dictionary to add the paths. Defaults to None.
            full_path (bool, optional): True directory names include full path. Defaults to True.
            fcn_call (function, optional): Calls function fcn_call(full_filePath). Defaults to None.

        Returns:
            _type_: _description_
        """   
        if not os.path.exists(src_path):
            return file_structure

        # First call
        if file_structure is None:
            file_structure = {}
        if item_name is None:
            item_name = os.path.basename(src_path.rstrip(os.sep))

        contents = []

        for item in os.listdir(src_path):
            try:
                src_item = os.path.join(src_path, item)

                # FILE
                if os.path.isfile(src_item):
                    if fcn_call:
                        contents.append(fcn_call(src_item))
                    else:
                        contents.append(item)

                # DIRECTORY
                elif os.path.isdir(src_item):
                    sub_name = item if full_path else os.path.basename(item)
                    sub_structure = self.get_file_structure_from_active_path(
                        src_item,
                        sub_name,
                        {},
                        full_path,
                        fcn_call,
                        show_progress=False
                    )
                    contents.append(sub_structure)
            except PermissionError:
                continue

        file_structure[item_name] = contents
        return file_structure

    @staticmethod
    def fix_separator_in_path(a_path:str,add_sep_start=False):
        """Adds the separator to a path end. Replaces // for / in the start (linux)."""
        if os.name == 'nt':
            if add_sep_start and not a_path.startswith(os.sep) and ":" not in a_path:
                a_path = os.sep + a_path 
            if a_path.startswith(os.sep+os.sep):
                a_path=a_path[1:]
            if a_path.endswith((os.sep,'\\','/')):
                return a_path   
        else:
            if add_sep_start and not a_path.startswith(os.sep):
                a_path = os.sep + a_path 
            if a_path.startswith(os.sep+os.sep):
                a_path=a_path[1:]
            if a_path.endswith((os.sep,'\\','/')):
                return a_path
        return a_path + os.sep    
    
    @staticmethod
    def remove_separator_in_path_end(a_path:str):
        """Removes the separator in a path end."""
        if a_path and a_path.endswith((os.sep,'\\','/')) and len(a_path)>1:
            return a_path[:-1]
        return a_path     

    @staticmethod
    def remove_separator_in_path_start(a_path:str):
        """Removes the separator in a path start."""
        if a_path and a_path.startswith((os.sep,'\\','/')) and len(a_path)>1:
            return a_path[1:]
        return a_path  

    @staticmethod
    def extract_parent_path(filename: str, with_separator: bool = True) -> str:
        """Extracts parent path of a path+filename string

        Args:
            filename (str): path+filename
            with_separator (bool, optional): return path including the separator. Defaults to True.

        Returns:
            str: string with path
        """
        if filename.endswith((os.sep,'\\','/')):
             filename=filename[:len(filename)-1]
        fn = os.path.basename(filename)  # returns just the name
        fpath = os.path.abspath(filename)
        if with_separator:
            fpath = fpath.replace(fn, "")
        else:
            fpath = fpath.replace(os.sep + fn, "")
        return fpath    
    
    @staticmethod
    def remove_empty_folders(folder_path):
        """removes empty folders in a given path

        Args:
            folder_path (str): path
        """
        for root, dirs, files in os.walk(folder_path):
            if not files and not dirs:  # Check if directory is empty
                dir_path = os.path.join(root)
                print(f"Removing empty folder: {dir_path}")
                os.rmdir(dir_path)  # Remove the empty folder

    @staticmethod
    def get_app_path() -> str:
        """Gets Appliction path

        Returns:
            str: Application path
        """
        # determine if application is a script file or frozen exe
        application_path = ""
        if getattr(sys, "frozen", False):
            application_path = os.path.dirname(sys.executable)
        elif __file__:
            application_path = os.path.dirname(__file__)
        return application_path

    @staticmethod
    def rename_folder(src_path: str, new_name: str) -> bool:
        """
        Renames a folder from src_path to new_name.
        
        Args:
            src_path (str): The source path of the folder to be renamed.
            new_name (str): The new name for the folder.
            
        Returns:
            bool: True if the rename operation is successful, False otherwise
        """
        # Check if the source directory exists
        if not os.path.exists(src_path):
            print(f"Source directory '{src_path}' does not exist.")
            return False
        # Construct the new path with the new name
        dst_path = os.path.join(os.path.dirname(src_path), new_name)
        try:
            # Rename the folder using os.rename()
            os.rename(src_path, dst_path)
            print(f"Folder '{src_path}' renamed to '{dst_path}'")
            return True
        except Exception as eee:
            print(f"Error renaming folder {src_path}: {eee}")
            return False
    
    @staticmethod
    def validate_path(path: str) -> bool:
        """
        Validate the input path.
        
        Args:
            path (str): The input path to be validated.
        
        Returns:
            bool: True if the path is valid, False otherwise.
        """

        # Check for empty string
        if not path.strip():
            return False

        # Check length of path
        if len(path) > 256:  # windows & ubuntu limit, adjust as n
            print(f"Path '{path}' exceeds maximum allowed length (256 characters).")
            return False
        if os.path.exists(path):
            print(f"{path} exists")
            if os.path.isdir(path):
                print(f"{path} is a valid directory!")
                return True
            print(f"{path} is not a directory!")
        else:
            print(f"{path} Does not exists")
        return False
    
    def get_possible_path_list(self,path,joker='*')->list[str]:
        """Use glob to find files or directories with patterns

        Args:
            path (str): path as pattern

        Returns:
            list: list of patterns found
        """
        try:
            file_exist,is_file = self.validate_path_file(path)
            if file_exist and not is_file:
                return gb.glob(os.path.join(path, joker))   
            elif file_exist and is_file: 
                return gb.glob(self.extract_path(path,True) + joker)
            return [path]
        except Exception as eee:
            print(f"Error Glob: {eee}")
            return []

    def get_possible_file_list(self, path, joker='*'):
        """Use glob to find files or directories with patterns

        Args:
            path (str): path as pattern
            joker ('*'): wildcard character

        Returns:
            list: list of paths found
        """
        try:
            file_exist, is_file = self.validate_path_file(path)
            
            if file_exist and not is_file:
                # Use glob to find files with the specified extension in the directory or its subdirectories
                pattern = f"{path}/**/{joker}"
                return [file for file in gb.glob(pattern)]
                
            elif file_exist and is_file: 
                return [path]
                
            else:
                return []
        except Exception as eee:
            print(f"Error Glob: {eee}")
            return []
    
    def validate_path_file(self,pathfile: str) -> tuple[bool]:
        """
        Validate the input file with path.
        
        Args:
            pathfilepath (str): The input path and file name to be validated.
        
        Returns:
            tuple[bool]: (file_exist, is_file)
        """
        if not pathfile:
            return False,False
        # Check for empty string
        if not pathfile.strip():
            return False,False

        # Check length of path
        if len(pathfile) > 256:  # windows & ubuntu limit, adjust as n
            print(f"Path '{pathfile}' exceeds maximum allowed length (256 characters).")
            return False,False
        
        file_exist = False
        is_file = False
        if os.path.exists(pathfile):
            #print(f"{pathfile} exists")
            pathfile_mod=self.fix_separator_in_path(pathfile)
            if os.path.isdir(pathfile_mod):
                file_exist = True
                is_file = False
            elif os.path.isfile(pathfile):
                file_exist = True
                is_file = True
        return file_exist, is_file 
           
    