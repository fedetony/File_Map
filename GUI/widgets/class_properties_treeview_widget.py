from datetime import datetime
from PyQt6 import QtCore, QtGui, QtWidgets

from PyQt6 import QtCore, QtGui, QtWidgets

from controllers.class_filemap_cli_manager import FileMapCliManager
from functional.class_icons import Icons
from functional.class_text_renderer import TextRenderer

from widgets.class_explorer_tree_widget import *
from models.class_style_provider import TEXT_ICONS

NODE_HIDDEN_PROPERTIES = {
    "parent",
    "children",
}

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
