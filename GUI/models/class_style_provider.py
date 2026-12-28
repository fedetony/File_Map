# class_style_provider.py
from enum import Enum, auto
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QIcon
from controllers.class_tree_node_manager import TreeNode
from functional.class_icons import Icons
from class_file_manipulate import FileManipulate
import os
FM=FileManipulate()

TEXT_ICONS = {
    # ------------------------------------------------------
    # Color / visual
    # ------------------------------------------------------
    "database":       "🗄️",
    "map":            "🗺️",
    "dir":            "📁",
    "file":           "📄",
    "folder_open":    "📂",
    "document":       "📃",
    "hard_drive":     "💽",
    "disk":           "💾",
    "computer":       "💻",
    "server":         "🖥️",
    "device":         "📱",
    "usb":            "🔌",
    "link":           "🔗",
    "search":         "🔍",
    "settings":       "⚙️",
    "tools":          "🛠️",
    "folder_sync":    "🔄",

    # Status
    "online":         "🟢",
    "offline":        "🔴",
    "warning":        "🟡",
    "info":           "🔵",
    "unknown":        "⚪",
    "busy":           "🟠",

    # Actions
    "selected":       "☑️",
    "unchecked":      "⬜",
    "add":            "➕",
    "remove":         "➖",
    "delete":         "🗑️",
    "refresh":        "🔄",
    "download":       "⬇️",
    "upload":         "⬆️",
    "export":         "📤",
    "import":         "📥",
    "play":           "▶️",
    "stop":           "⏹️",
    "pause":          "⏸️",

    # Technical
    "mount":          "📌",
    "serial":         "🔢",
    "id":             "🏷️",
    "path":           "🛣️",
    "time":           "🕐",
    "calendar":       "📅",
    "size":           "📏",
    "count":          "🔢",

    # Results / feedback
    "success":        "✅",
    "error":          "❌",
    "warning_sign":   "⚠️",
    "info_sign":      "ℹ️",
    "question":       "❓",
    "star":           "⭐",
    "favorite":       "❤️",
    "new":            "🆕",

    # ------------------------------------------------------
    # Monochrome / technical
    # ------------------------------------------------------
    "mono_active":    "●",
    "mono_inactive":  "○",
    "mono_database":  "▣",
    "mono_map":       "▦",
    "mono_file":      "▤",
    "mono_device":    "▰",
    "mono_selected":  "▸",
    "mono_action":    "→",
    "mono_mount":     "⌂",
    "mono_serial":    "⌁",
    "mono_warning":   "⚠",
    "mono_success":   "✓",
    "mono_error":     "×",
    "mono_info":      "ⓘ",
    "mono_unknown":   "?",
}



class NodeVisualState(Enum):
    NORMAL = auto()
    SELECTED = auto()
    BLOODLINE = auto()
    LOCKED = auto()
    HIDDEN = auto()
    EXIST = auto()
    FILTERED = auto()

class OptionStyle:
    """Base styling for popup options."""

    def text(self, option: str, path: str):
        return option

    def tooltip(self, option: str, path: str):
        return None

    def foreground(self, option: str, path: str):
        return None

    def background(self, option: str, path: str):
        return None

    def font(self, option: str, path: str):
        return None

    def icon(self, option: str, path: str):
        return None

    def add_icon_to_item(self, item, option, path):
        """Configure the item's icon."""
        pass

class TreeStyle:
    # Base to be overwritten
    def text(self, node:TreeNode):
        return node.name

    def tooltip(self, node):
        return None

    def foreground(self, node):
        return None

    def background(self, node):
        return None

    def font(self, node):
        return None

    def icon(self, node):
        return None

class TreeStyleProvider:
    # Base to be overwritten
    def get_style(self, node:TreeNode, role):
        return None
    
    def get_node_state(self,node:TreeNode):
        
        if node.filtered:
            return NodeVisualState.FILTERED
        
        if node.hidden:
            return NodeVisualState.HIDDEN
        
        if node.locked:
            return NodeVisualState.LOCKED

        if node.selected:
            return NodeVisualState.SELECTED

        if node.selected_children:
            return NodeVisualState.BLOODLINE
        
        
        if node.i_exist:
            return NodeVisualState.EXIST

        return NodeVisualState.NORMAL

class ExportTreeStyle:

    def text(self, node: TreeNode) -> str:
        return node.name

    def branch(self, node: TreeNode, is_last: bool) -> str:
        return "└── " if is_last else "├── "

    def indent(self, node: TreeNode, is_last: bool) -> str:
        return "    " if is_last else "│   "
    
    def indent_prefix(self, node: TreeNode, is_last: bool) -> str:
        return ""
    
    def indent_postfix(self, node: TreeNode, is_last: bool) -> str:
        return ""

#####################################
# Default Styles
#####################################
class DefaultFileOptionStyle(OptionStyle):

    def __init__(self):
        self.icons = Icons()

    def icon(self, option: str, path: str):
        if os.path.isdir(path):
            return self.icons.icon("folder solid", "#f5c211")

        if os.path.isfile(path):
            return self.icons.icon("document solid", "#f6f5f4")

        return None
    
    def add_icon_to_item(self, item, option, path):
        icon = self.icon(option,path)
        if not icon:
            return
        try:
            item.setIcon(icon)
        except:
            pass

class DBFileOptionStyle(OptionStyle):

    def __init__(self):
        self.icons = Icons()

    def set_get_path_to_iam_callback(self,callback):
        self.path_iam=callback

    def icon(self, option: str, path: str):
        if not hasattr(self, "path_iam"):
            return None
        
        if self.path_iam(path) == "dir":
            return self.icons.icon("folder solid", "#f5c211")

        if self.path_iam(path) == "file":
            return self.icons.icon("document solid", "#f6f5f4")
        
        if self.path_iam(path) == "database":
            return self.icons.icon("circle stack", "#3584e4")
        
        if self.path_iam(path) == "map":
            return self.icons.icon("map", "#26a269")

        return None
    
    def add_icon_to_item(self, item, option, path):
        icon = self.icon(option,path)
        if not icon:
            return
        try:
            item.setIcon(icon)
        except:
            pass

class DefaultExportStyle(ExportTreeStyle):
    def text(self, node: TreeNode) -> str:
        txt=""
        if node.i_am in ("file","dir") and isinstance(node.size,(int | float)):
            node_size_txt=FM.get_size_str_formatted(node.size,33,True)
            node_size_txt=node_size_txt.replace(".00 By"," Bytes").strip()
            txt += f"{node_size_txt} ─ "
        txt += node.name
        if node.i_am == "dir" and len(node.children)==0:
            txt += '─¤'  # ‡ • † × · ¤ ▶
        return txt

    def branch(self, node, is_last):
        if node.i_am == "root":
            return "• " 
        if node.i_am == "database":
            return "‡── " 
        if node.i_am == "map":
            return "▶── " 
        if node.i_am == "dir":
            return "└── " if is_last else "├── "
        return "└─ " if is_last else "├─ "

    def indent(self, node: TreeNode, is_last: bool) -> str:
        if node.i_am == "root":
            return "  "
        return "    " if is_last else "│   "
    
    def indent_prefix(self, node: TreeNode, is_last: bool) -> str:
        if node.i_am == "root":
            return ""
        return "↓"
    
    def indent_postfix(self, node: TreeNode, is_last: bool) -> str:
        return ""

class DefaultExplorerStyle(TreeStyle):

    def text(self, node:TreeNode):

        prefix = ""

        if node.locked:
            prefix += "🔒•"

        if node.i_am == "dir":
            return f"{prefix}📁 {node.name}"

        return f"{prefix}{node.name}"

    def tooltip(self, node)->str:
        txt = [
            f"Name : {node.name}",
            f"ID   : {node.id}",
            f"Type : {node.i_am}"
        ]

        if node.path:
            txt.append(f"Path : {node.path}")

        if node.i_am == "file" and isinstance(node.size,(int | float)):
            node_size_txt=FM.get_size_str_formatted(node.size,33,True)
            node_size_txt=node_size_txt.replace(".00 By"," Bytes").strip()
            txt.append(f"Size : {node_size_txt}")

        return "\n".join(txt)

    def icon(self, node)-> QIcon | None:
        return None    

class DefaultTreeStyle(TreeStyleProvider):
    """
    DisplayRole         -> str
    ToolTipRole         -> str
    StatusTipRole       -> str
    WhatsThisRole       -> str

    DecorationRole      -> QIcon | QPixmap

    ForegroundRole      -> QColor | QBrush
    BackgroundRole      -> QColor | QBrush

    FontRole            -> QFont

    TextAlignmentRole   -> Qt.AlignmentFlag

    CheckStateRole      -> Qt.CheckState

    SizeHintRole        -> QSize

    UserRole+N          -> anything
    """
    def get_style(self, node:TreeNode, role:Qt.ItemDataRole):
        state= self.get_node_state(node)

        if role == Qt.ItemDataRole.ForegroundRole: #-> QColor / QBrush
            if state in (NodeVisualState.SELECTED, NodeVisualState.BLOODLINE):
                if state == NodeVisualState.SELECTED:
                    return QColor(0,180,0)

                if state == NodeVisualState.BLOODLINE:
                    return QColor(50,120,255)
            else:
                if state == NodeVisualState.LOCKED:
                    return QColor("orange")
                if state == NodeVisualState.HIDDEN:
                    return QColor("gray")
                if state == NodeVisualState.FILTERED:
                    return QColor("gray")

        if role == Qt.ItemDataRole.FontRole: 
            font = QFont()

            if state in (
                NodeVisualState.SELECTED,
                NodeVisualState.BLOODLINE
            ):
                font.setBold(True)

            if state == NodeVisualState.LOCKED:
                font.setItalic(True)
            
            if state == NodeVisualState.FILTERED:
                font.setStrikeOut(True)

            return font
        
        if role == Qt.ItemDataRole.UserRole:
            return node.id
        if role == Qt.ItemDataRole.UserRole + 1:
            return node.path

        return None
#######################################
# Example Theme
#####################################
class MyDarkTheme(TreeStyleProvider):
    # Example
    def get_style(self,node,state,role):

        if role == Qt.ItemDataRole.ForegroundRole:

            if state == NodeVisualState.SELECTED:
                return QColor("#7FFF00")

            if state == NodeVisualState.BLOODLINE:
                return QColor("#FFAA00")
    # In settings you can add
    # model.style_provider = MyDarkTheme()
    # model.layoutChanged.emit()

class OrangeTheme(TreeStyleProvider):

    def get_style(self, node, role):
        state = self.get_node_state(node)
        if role == Qt.ItemDataRole.ForegroundRole:
            if state == NodeVisualState.SELECTED:
                return QColor("lime")

            if state == NodeVisualState.BLOODLINE:
                return QColor("orange")

        if role == Qt.ItemDataRole.FontRole:
            font = QFont()
            if state != NodeVisualState.NORMAL:
                font.setBold(True)

            return font

class DBSelectionTreeStyle(TreeStyleProvider):
    """
    Selection tree style
    """
    def get_style(self, node:TreeNode, role:Qt.ItemDataRole):
        state= self.get_node_state(node)

        if role == Qt.ItemDataRole.ForegroundRole:
            # -------------------------------------------------
            # Structural nodes
            # -------------------------------------------------
            if node.i_am == "root":
                return QColor("#7A8F82")       # muted sage

            if node.i_am == "database":
                return QColor("#D6A84F")       # warm amber/gold

            if node.i_am == "map":
                if node.i_exist:
                    return QColor("#d1ce22")   # existing map - green
                else:
                    return QColor("#B07A5A")   # missing map - muted orange/brown
            
            # LOCKED always wins
            if state == NodeVisualState.LOCKED:
                if node.i_exist:
                    return QColor("#6F8F7A")   # muted green-gray
                else:
                    return QColor("#8A8F98")   # neutral gray
            
            # HIDDEN
            if state == NodeVisualState.HIDDEN:
                if node.i_exist:
                    return QColor("#A6ADB5")  # muted blue-gray
                else:
                    return QColor("#C4C8CE")  # soft neutral gray
            
            # FILTERED
            if state == NodeVisualState.FILTERED:
                if node.i_exist:
                    return QColor("#6E7D8F")  # muted blue-gray
                else:
                    return QColor("#393B3F")  # some darker gray

            # Selected
            if state == NodeVisualState.SELECTED:
                if node.i_exist:
                    return QColor("#14B163")   # strong green
                else:
                    return QColor("#3B82F6")   # blue

            # Bloodline
            if state == NodeVisualState.BLOODLINE:
                if node.i_exist:
                    return QColor("#32B4DB")   # cyan
                else:
                    return QColor("#60A5FA")   # light blue


        if role == Qt.ItemDataRole.FontRole: 
            font = QFont("Consolas")
            #font.setPointSize(10)

            if state in (
                NodeVisualState.SELECTED,
                NodeVisualState.BLOODLINE
            ):
                font.setBold(True)

            if state == NodeVisualState.LOCKED:
                font.setItalic(True)

            return font
        
        if role == Qt.ItemDataRole.UserRole:
            return node.id
        if role == Qt.ItemDataRole.UserRole + 1:
            return node.path

        return None

class DBSelectionExplorerStyle(TreeStyle):

    def text(self, node:TreeNode):
        node_size_txt=""
        if node.i_am in ["file","dir"] and isinstance(node.size,(int | float)):
            node_size_txt=FM.get_size_str_formatted(node.size,10,True)
            node_size_txt=node_size_txt.replace(".00 By"," Bytes")

        prefix = ""
        if node.i_exist:
            prefix += "✓"
        else:
            prefix += "-"

        if node.locked:
            prefix += "🔒"

        if node.i_am == "dir":
            return f"{prefix}{node_size_txt}📁 {node.name}"

        return f"{prefix}{node_size_txt}📄 {node.name}"

    def tooltip(self, node:TreeNode)->str:
        txt = [
            f"Name : {'🔒' if node.locked else ''} {node.name}",
            f"ID   : {node.id}",
            f"Type : {node.i_am}"
        ]

        if node.path:
            if node.i_exist:
                txt.append(f"Path : ✓ {node.path}")
            else:
                txt.append(f"Path : ✗ {node.path}")

        if node.i_am in ["file","dir"] and isinstance(node.size,(int | float)):
            node_size_txt=FM.get_size_str_formatted(node.size,10,True)
            node_size_txt=node_size_txt.replace(".00 By"," Bytes").strip()
            txt.append(f"Size : {node_size_txt}")

        return "\n".join(txt)

    def icon(self, node)-> QIcon | None:
        return None    

class RepDupExplorerStyle(TreeStyle):

    def text(self, node:TreeNode):
        node_size_txt=""
        if node.i_am in ["file","dir"] and isinstance(node.size,(int | float)):
            node_size_txt=FM.get_size_str_formatted(node.size,10,True)
            node_size_txt=node_size_txt.replace(".00 By"," Bytes")
            node_size_txt=node_size_txt.strip()

        prefix = ""
        if node.i_exist:
            prefix += "✓"
        else:
            prefix += ""

        if node.locked:
            prefix += "🔒"

        if node.i_am == "dir":
            return f"{prefix}📁 {node.name} ({node_size_txt})"
        if node.i_am == "file":
            return f"{prefix}📄 {node.name} ({node_size_txt})"
        if node.i_am == "md5":
            if node.selected_count==1:
                icon="🟢"
            elif node.selected_count==0 and len(node.children)>0:    
                icon="🔴"
            elif node.selected_count >1 and node.selected_count!=len(node.children):
                icon="🟡"
            elif node.selected_count >1 and node.selected_count==len(node.children):
                icon="⚪"                
            else:
                icon="🔵"
            return f"{prefix}{icon} {node.name} ({node.quantity})"
        
        return f"{node.name}"

    def tooltip(self, node:TreeNode)->str:
        txt = [
            f"Name : {'🔒' if node.locked else ''} {node.name}",
            f"ID   : {node.id}",
            f"Type : {node.i_am}"
        ]

        if node.path:
            if node.i_exist:
                txt.append(f"Path : ✓ {node.path}")
            else:
                txt.append(f"Path : ✗ {node.path}")

        if node.i_am in ["file","dir"] and isinstance(node.size,(int | float)):
            node_size_txt=FM.get_size_str_formatted(node.size,10,True)
            node_size_txt=node_size_txt.replace(".00 By"," Bytes").strip()
            txt.append(f"Size : {node_size_txt}")
        
        if node.i_am in ["md5"] and isinstance(node.quantity,(int | float)):
            txt.append(f"Quantity : {node.quantity}")

        return "\n".join(txt)

    def icon(self, node)-> QIcon | None:
        return None    

class RepDupTreeStyle(TreeStyleProvider):

    def __init__(self, reviewed_ids=None):
        super().__init__()
        self.reviewed_ids = (
            reviewed_ids if reviewed_ids is not None else set()
        )
    
    def clear_reviewed(self):
        self.reviewed_ids = set()

    def get_style(self, node: TreeNode, role: Qt.ItemDataRole):
        state = self.get_node_state(node)

        if role == Qt.ItemDataRole.ForegroundRole:

            # Preserve the existing selection colors
            if state == NodeVisualState.SELECTED:
                return QColor("#00B45A") if node.i_exist else QColor("#3B82F6")

            if state == NodeVisualState.BLOODLINE:
                return QColor("#32B4DB") if node.i_exist else QColor("#60A5FA")

            if state == NodeVisualState.LOCKED:
                return QColor("#6F8F7A") if node.i_exist else QColor("#8585B5")

            if state == NodeVisualState.HIDDEN:
                return QColor("#A6C4AE") if node.i_exist else QColor("#B8B8D9")
            
            if state == NodeVisualState.FILTERED:
                return QColor("#7F8D83") if node.i_exist else QColor("#5C5C85")

            # # Unreviewed items get a subtle amber text color
            # if node.id not in self.reviewed_ids:
            #     return QColor("#D6A84F")

        # if role == Qt.ItemDataRole.BackgroundRole:
        #     # Subtle background to identify items still needing review
        #     if node.id not in self.reviewed_ids:
        #         return QColor("#352D20")

        if role == Qt.ItemDataRole.FontRole:
            font = QFont("Consolas")

            if state in (
                NodeVisualState.SELECTED,
                NodeVisualState.BLOODLINE,
            ):
                font.setBold(True)

            if state == NodeVisualState.LOCKED:
                font.setItalic(True)

            return font

        if role == Qt.ItemDataRole.UserRole:
            return node.id

        if role == Qt.ItemDataRole.UserRole + 1:
            return node.path

        return None
