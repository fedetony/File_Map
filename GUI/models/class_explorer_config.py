# class_explorer_config.py
from dataclasses import dataclass, field

from typing import Callable, Any
from models.class_style_provider import (
    DefaultExplorerStyle,
    DefaultTreeStyle,
)

from models.class_enums_definitions import (SelectionByTypeMode, 
                                            SelectionMode, 
                                            CheckBoxMode, 
                                            VisibilityMode)
from models.class_action_provider import DefaultFileActionProvider
from models.class_lazy_loader import LazyLoaderProvider
from models.class_filter_provider import DefaultFilterProvider

@dataclass
class ExplorerConfig:
    # tree behavior
    lazy_loading: bool = True
    lazy_loader: Callable| LazyLoaderProvider | None = None
    # ui
    show_path_edit: bool = True
    show_context_menu: bool = True
    show_label: bool = True
    show_filter: bool = True
    # selection
    selection_by_type_mode: SelectionByTypeMode = (SelectionByTypeMode.ANY)
    checkbox_mode: CheckBoxMode = (CheckBoxMode.CHECKBOX)
    selection_mode: SelectionMode = (SelectionMode.MULTI)
    visibility_mode: VisibilityMode = (VisibilityMode.VISIBLE)
    # providers
    provider = None
    # styles
    explorer_style = DefaultExplorerStyle()
    tree_style = DefaultTreeStyle()
    # actions
    action_provider = DefaultFileActionProvider()
    # filtering
    filter_provider = DefaultFilterProvider()
    # root node
    root_node = None
    # additional fileld # Treecolumn
    extra_columns: list = field(default_factory=list)

from dataclasses import dataclass, field
from typing import Callable

from models.class_style_provider import (
    DefaultExplorerStyle,
    DefaultTreeStyle,
)
from models.class_enums_definitions import (
    SelectionByTypeMode,
    SelectionMode,
    CheckBoxMode,
)
from models.class_action_provider import DefaultFileActionProvider
from models.class_lazy_loader import LazyLoaderProvider
from models.class_filter_provider import DefaultFilterProvider


@dataclass
class ExplorerConfig:

    # Tree behavior
    lazy_loading: bool = True
    lazy_loader: LazyLoaderProvider | Callable | None = None

    # UI
    show_path_edit: bool = True
    show_context_menu: bool = True
    show_label: bool = True
    show_filter: bool = True

    # Selection
    selection_by_type_mode: SelectionByTypeMode = SelectionByTypeMode.ANY
    checkbox_mode: CheckBoxMode = CheckBoxMode.CHECKBOX
    selection_mode: SelectionMode = SelectionMode.MULTI
    visibility_mode: VisibilityMode = VisibilityMode.VISIBLE
    # Providers
    provider: object = None

    # Styles
    explorer_style: DefaultExplorerStyle = field(
        default_factory=DefaultExplorerStyle
    )
    tree_style: DefaultTreeStyle = field(
        default_factory=DefaultTreeStyle
    )

    # Actions
    action_provider: DefaultFileActionProvider = field(
        default_factory=DefaultFileActionProvider
    )

    # Filtering
    filter_provider: DefaultFilterProvider = field(
        default_factory=DefaultFilterProvider
    )

    # Root node
    root_node: object = None

    # Additional columns
    extra_columns: list = field(default_factory=list)
