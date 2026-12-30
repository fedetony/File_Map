# class_filter_data.py
from dataclasses import dataclass
from typing import Any, Callable

from enum import Enum, auto

class SubtreeResult(Enum):
    COULD_MATCH_IN_SUBTREE = auto() 
    COULD_NOT_MATCH_IN_SUBTREE = auto()
    UNKNOWN = auto()

from controllers.class_tree_node_manager import TreeNode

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
    # NEW: subtree evaluation
    subtree_predicate: Callable | None = None 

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
    
    def evaluate_subtree(self, node):
        if not self.enabled:
            return SubtreeResult.COULD_MATCH_IN_SUBTREE

        if self.subtree_predicate is None:
            return SubtreeResult.UNKNOWN

        result = self.subtree_predicate(
            node,
            self.value,
        )

        if not isinstance(result, SubtreeResult):
            raise TypeError(
                f"Invalid subtree result for filter {self.id!r}")

        return result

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

#--------------------------------------------------------
# FIELDS
#--------------------------------------------------------

# Field configuration
FILTER_FIELD_TYPES = {
        "name": "text",
        "i_am": "node_type",
        "path": "path",
        "size": "size",
        "itempath": "path",
        "info.filepath": "path",
        "info.filename": "filename",
        "info.md5": "alphanumeric",
        "info.size": "size",
        "info.dt_file_created": "datetime",
        "info.dt_file_accessed": "datetime",
        "info.dt_file_modified": "datetime",
        "db": "text",
        "map": "filename",
        "mount": "mount",
        "serial": "optional_text",
        "quantity": "optional_integer",
        "id": "integer",
        "db_id": "optional_integer",
    }

NODE_FIELD_NAMES=list(FILTER_FIELD_TYPES.keys())

FILTER_ALLOWED_OPERATORS = {
        "text": {
            "contains", "not_contains",
            "equals", "not_equals",
            "startswith", "endswith",
            "glob", "regex",
            "is_empty", "is_not_empty",
        },

        "path": {
            "contains", "not_contains",
            "equals", "not_equals",
            "startswith", "endswith",
            "glob", "regex",
            "is_empty", "is_not_empty",
        },

        "filename": {
            "contains", "not_contains",
            "equals", "not_equals",
            "startswith", "endswith",
            "glob", "regex",
            "is_empty", "is_not_empty",
        },

        "alphanumeric": {
            "contains", "equals", "not_equals",
            "is_empty", "is_not_empty",
        },

        "node_type": {
            "equals", "not_equals",
        },

        "size": {
            "equals", "not_equals",
            "gt", "gte", "lt", "lte",
        },

        "datetime": {
            "equals", "not_equals",
            "gt", "gte", "lt", "lte",
        },

        "integer": {
            "equals", "not_equals",
            "gt", "gte", "lt", "lte",
        },

        "optional_integer": {
            "equals", "not_equals",
            "gt", "gte", "lt", "lte",
            "is_empty", "is_not_empty",
        },

        "optional_text": {
            "contains", "not_contains",
            "equals", "not_equals",
            "startswith", "endswith",
            "glob", "regex",
            "is_empty", "is_not_empty",
        },

        "mount": {
            "equals", "not_equals",
            "contains",
            "is_empty", "is_not_empty",
        },
    }

NODE_TYPES = [
        "dir",
        "file",
        "md5",
        "database",
        "map",
    ]

NO_VALUE_OPERATORS = {
    "is_empty",
    "is_not_empty",
}



@dataclass(frozen=True)
class FilterField:
    key: str
    label: str
    category: str
    value_type: str

    source: str = "node"
    operations: tuple = ()

    nullable: bool = False
    enabled: bool = True


FILTER_FIELDS = [

    # -------------------------------------------------
    # TREE
    # -------------------------------------------------

    FilterField(
        "name", "Name", "Tree", "text",
        operations=("contains", "not_contains",
                    "equals", "not_equals",
                    "startswith", "endswith", "regex")
    ),

    FilterField(
        "i_am", "Node type", "Tree", "node_type",
        operations=("equals", "not_equals")
    ),

    FilterField(
        "id", "Node ID", "Tree", "integer",
        operations=("equals", "gt", "lt")
    ),

    FilterField(
        "level", "Level", "Tree", "integer",
        operations=("equals", "gt", "lt", "gte", "lte")
    ),

    FilterField(
        "path", "Full path", "Tree", "path",
        operations=("contains", "equals", "startswith",
                    "endswith", "regex")
    ),

    FilterField(
        "size", "Tree size", "Tree", "size",
        operations=("equals", "gt", "gte", "lt", "lte")
    ),

    FilterField(
        "quantity", "Quantity", "Tree", "optional_integer",
        nullable=True,
        operations=("equals", "gt", "lt",
                    "is_empty", "is_not_empty")
    ),

    FilterField(
        "num_files", "Number of files", "Tree", "optional_integer",
        nullable=True,
        operations=("equals", "gt", "lt")
    ),

    FilterField(
        "num_dirs", "Number of directories", "Tree", "optional_integer",
        nullable=True,
        operations=("equals", "gt", "lt")
    ),

    # -------------------------------------------------
    # FILESYSTEM
    # -------------------------------------------------

    FilterField(
        "i_exist", "Exists in filesystem", "Filesystem", "boolean",
        operations=("equals",)
    ),

    FilterField(
        "mount", "Mount", "Filesystem", "mount",
        nullable=True,
        operations=("equals", "not_equals", "contains",
                    "is_empty", "is_not_empty")
    ),

    FilterField(
        "serial", "Device serial", "Filesystem", "optional_text",
        nullable=True,
        operations=("equals", "contains",
                    "is_empty", "is_not_empty")
    ),

    FilterField(
        "itempath", "Mapped item path", "Filesystem", "path",
        operations=("contains", "equals", "startswith")
    ),

    # -------------------------------------------------
    # DATABASE MAPPING
    # -------------------------------------------------

    FilterField(
        "db", "Database", "Database", "text",
        operations=("equals", "contains")
    ),

    FilterField(
        "map", "Database map", "Database", "text",
        operations=("equals", "contains")
    ),

    FilterField(
        "db_id", "Database record ID", "Database", "optional_integer",
        nullable=True,
        operations=("equals", "gt", "lt",
                    "is_empty", "is_not_empty")
    ),
]


FILTER_TYPE_HINTS = {
    "id": "integer",
    "dt_data_created": "datetime",
    "dt_data_modified": "datetime",
    "filepath": "path",
    "filename": "filename",
    "md5": "alphanumeric",
    "size": "size",
    "dt_file_created": "datetime",
    "dt_file_accessed": "datetime",
    "dt_file_modified": "datetime",
}

def infer_filter_type(field_name):

    return FILTER_TYPE_HINTS.get(
        field_name,
        "text"
    )

def get_filter_operations(value_type):

    return tuple(
        FILTER_ALLOWED_OPERATORS.get(
            value_type,
            FILTER_ALLOWED_OPERATORS["text"]
        )
    )

def build_filter_fields(database_maps):

    fields = {}

    for db_map in database_maps:

        db_fields = get_database_filter_fields(
            db_map.fields
        )

        for item in db_fields:
            fields[item.key] = item

    return list(fields.values())

def get_database_filter_fields(fields):

    result = []

    for field_name in fields:

        value_type = infer_filter_type(field_name)

        result.append(
            FilterField(
                key=f"info.{field_name}",
                label=field_name,
                category="Record",
                value_type=value_type,
                source="info",
                operations=get_filter_operations(value_type),
            )
        )

    return result

def get_all_filter_fields(database_maps=None):

    fields = {
        item.key: item
        for item in FILTER_FIELDS
    }

    if database_maps:
        for db_map in database_maps:

            for item in get_database_filter_fields(
                db_map.fields
            ):
                fields[item.key] = item

    return list(fields.values())


def get_filter_field_types(database_maps=None):

    return {
        item.key: item.value_type
        for item in get_all_filter_fields(database_maps)
    }


def get_filter_field_names(database_maps=None):

    return [
        item.key
        for item in get_all_filter_fields(database_maps)
    ]