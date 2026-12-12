# class_filter_data.py
from dataclasses import dataclass
from typing import Any, Callable

from controllers.class_tree_node_manager import TreeNode


FILTER_TYPES = [
    "name",
    "name_contains",
    "name_startswith",
    "name_endswith",
    "name_regex",
    "path_contains",
    "path_regex",
    "extension",
    "hidden_folders",
    "size",
    "date",
    "type",
]

SIZE_OPERATORS = [
    "==",
    "!=",
    ">",
    ">=",
    "<",
    "<=",
]

DATE_FIELDS = [
    "dt_data_created",
    "dt_data_modified",
    "dt_file_created",
    "dt_file_modified",
    "dt_file_accessed",
]

# ============================================================
# FILTER TYPE DESCRIPTIONS
# ============================================================

FILTER_DESCRIPTIONS = {
    "name": "Filename contains text.",
    "name_contains": "Filename contains text.",
    "name_startswith": "Filename starts with text.",
    "name_endswith": "Filename ends with text.",
    "name_regex": "Filename matches a regular expression.",
    "path_contains": "File path contains text.",
    "path_regex": "File path matches a regular expression.",
    "extension": "File extension matches.",
    "hidden_folders": "Show or hide hidden files and folders.",
    "size": "Compare file size.",
    "date": "Compare a file or database date.",
    "type": "Node type: file or dir.",
}


# ============================================================
# FILTER EDITOR DATA
# ============================================================

@dataclass
class FilterDefinition:

    id: str
    name: str
    operation: str
    operator: str
    value: Any

    enabled: bool = True
    description: str = ""

    @property
    def query(self):
        return (
            f"{self.operation}"
            f"{self.operator}"
            f"{self.value}"
        )


# ============================================================
# FILTER DATA
# ============================================================

@dataclass
class FilterData:

    # Identity
    id: str
    name: str

    # Filter definition
    filter_type: str
    value: Any

    # Field-based filtering
    field: str = ""
    operator: str = ""

    # Execution
    predicate: Callable | None = None
    validator: Callable | None = None
    formatter: Callable | None = None

    # State
    enabled: bool = True

    # Documentation
    description: str = ""

    # Optional UI metadata
    category: str = ""
    tags: tuple = ()

    def set_value(self, value: Any):
        if self.validator is not None:
            value = self.validator(value)
        self.value = value

    def matches(self, node: TreeNode) -> bool:
        if not self.enabled:
            return True

        if self.predicate is None:
            raise ValueError(
                f"Filter {self.id!r} has no predicate."
            )

        return bool(self.predicate(node, self.value))

    def display_value(self) -> str:
        if self.formatter is not None:
            return self.formatter(self.value)
        return str(self.value)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "filter_type": self.filter_type,
            "value": self.value,
            "field": self.field,
            "operator": self.operator,
            "enabled": self.enabled,
            "description": self.description,
            "category": self.category,
            "tags": list(self.tags),
        }

    @classmethod
    def from_dict(
        cls,
        data: dict,
        predicate=None,
        validator=None,
        formatter=None,
    ):
        if not isinstance(data, dict):
            raise TypeError("Filter data must be a dictionary.")

        return cls(
            id=data["id"],
            name=data["name"],
            filter_type=data["filter_type"],
            value=data.get("value"),
            field=data.get("field", ""),
            operator=data.get("operator", ""),
            predicate=predicate,
            validator=validator,
            formatter=formatter,
            enabled=data.get("enabled", True),
            description=data.get("description", ""),
            category=data.get("category", ""),
            tags=tuple(data.get("tags", [])),
        )
