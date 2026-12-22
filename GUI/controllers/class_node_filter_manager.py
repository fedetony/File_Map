# class_node_filter_manager.py

import fnmatch
import re

from typing import Any

from models.class_filter_data import FilterData
from dataclasses import dataclass
from typing import Callable, Any
from datetime import datetime


from controllers.class_tree_node_manager import TreeNode,TreeManager
# from controllers.class_filemap_cli_manager import FileMapCliManager
from models.class_filter_data import (
    FilterData,
    SIZE_OPERATORS,
    DATE_FIELDS,
    FILTER_DESCRIPTIONS,
)

def compile_regex(value):
    """
    Compile a regex value.

    Returns:
        compiled re.Pattern or None

    Raises:
        ValueError: invalid regular expression
    """

    if not value:
        return None

    if hasattr(value, "search"):
        return value

    try:
        return re.compile(str(value), re.IGNORECASE)
    except re.error as eee:
        raise ValueError(f"Invalid regular expression: {eee}")

# ============================================================
# EXPRESSION NODES
# ============================================================

@dataclass
class FilterNode:
    filter_id: str

@dataclass
class AndNode:
    children: list

@dataclass
class OrNode:
    children: list

FilterExpression = FilterNode | AndNode | OrNode

# Compatibility with existing widget imports
NodeFilter = FilterData


# ============================================================
# FIELD RESOLUTION
# ============================================================

class TreeFieldResolver:
    """
    Resolves arbitrary fields from TreeNode and Node.info.

    Supports:
        name
        node.name
        info
        info.filename
        info.filepath
        filepath
        info.metadata.author
        info[0]
        info.0
        children.0.name

    Does not access databases or trigger lazy loading.
    """

    _MISSING = object()

    @staticmethod
    def _tokenize(field):
        """
        Convert dotted and bracket notation into path tokens.
        """

        field = str(field).strip()

        # Convert [0] and ['key'] to dotted notation.
        field = re.sub(
            r"\[\s*(['\"]?)(.*?)\1\s*\]",
            lambda m: "." + m.group(2),
            field,
        )

        return [
            part for part in field.split(".")
            if part != ""
        ]

    @classmethod
    def _read_member(cls, obj, key):

        if isinstance(obj, dict):
            return obj.get(key, cls._MISSING)

        if isinstance(obj, (list, tuple)):

            try:
                index = int(key)

                if -len(obj) <= index < len(obj):
                    return obj[index]

            except (ValueError, TypeError):
                pass

            return cls._MISSING

        if isinstance(obj, (str, bytes)):
            return cls._MISSING

        try:
            return getattr(obj, key)
        except (AttributeError, TypeError):
            return cls._MISSING

    @classmethod
    def resolve(cls, node, field, default=None):
        """
        Resolve a field from a TreeNode.

        Unprefixed fields first check TreeNode attributes,
        then fall back to Node.info.
        """

        if node is None:
            return default

        if field is None:
            return default

        if isinstance(field, str) and field.strip() in ("", "node"):
            return node

        field = str(field).strip()

        if field.startswith("node."):
            field = field[5:]

        parts = cls._tokenize(field)

        if not parts:
            return node

        # Explicit info prefix.
        if parts[0] == "info":
            value = node.info
            parts = parts[1:]

        # Explicit node attributes.
        elif parts[0] in vars(node):
            value = node
        else:
            # Unprefixed lookup:
            # 1. TreeNode attribute
            # 2. Node.info dictionary/object
            value = cls._read_member(node, parts[0])

            if value is not cls._MISSING:
                parts = parts[1:]
            else:
                value = node.info

        for part in parts:

            if value is None:
                return default

            value = cls._read_member(value, part)

            if value is cls._MISSING:
                return default

        if value is cls._MISSING:
            return default

        return value

    @classmethod
    def exists(cls, node, field):
        """
        Distinguish a missing field from a field containing None.
        """

        marker = object()

        return cls.resolve(
            node,
            field,
            default=marker,
        ) is not marker

    @classmethod
    def all_values(cls, node, include_nested=True):
        """
        Return available node and info values.

        Nested dictionary values are represented using
        dotted field paths.
        """

        result = {}

        def flatten(prefix, value):

            result[prefix] = value

            if not include_nested:
                return

            if isinstance(value, dict):

                for key, child in value.items():
                    flatten(
                        f"{prefix}.{key}",
                        child,
                    )

            elif isinstance(value, (list, tuple)):

                for index, child in enumerate(value):
                    flatten(
                        f"{prefix}.{index}",
                        child,
                    )

        for key, value in vars(node).items():

            if key == "children":
                continue

            if key == "info" and isinstance(value, dict):

                result["info"] = value

                for info_key, info_value in value.items():
                    flatten(
                        f"info.{info_key}",
                        info_value,
                    )

            else:
                flatten(key, value)

        return result


# ============================================================
# FILTER OPERATORS
# ============================================================

class FilterOperators:

    @staticmethod
    def compare(actual, operator, expected):

        op = str(operator).lower()

        if op in ("exists", "is_not_none"):
            return actual is not None

        if op in ("not_exists", "is_none"):
            return actual is None

        if actual is None:
            return False

        if op in ("contains", "like"):
            return str(expected).casefold() in str(actual).casefold()

        if op == "not_contains":
            return str(expected).casefold() not in str(actual).casefold()

        if op == "startswith":
            return str(actual).casefold().startswith(
                str(expected).casefold()
            )

        if op == "endswith":
            return str(actual).casefold().endswith(
                str(expected).casefold()
            )

        if op == "wildcard":
            return fnmatch.fnmatch(
                str(actual).casefold(),
                str(expected).casefold()
            )

        if op == "regex":
            return bool(re.search(str(expected), str(actual), re.I))

        if op == "equals":
            return actual == expected

        if op == "not_equals":
            return actual != expected

        if op in ("gt", "greater_than"):
            return actual > expected

        if op in ("gte", "greater_equal"):
            return actual >= expected

        if op in ("lt", "less_than"):
            return actual < expected

        if op in ("lte", "less_equal"):
            return actual <= expected

        if op == "in":
            return actual in expected

        if op == "not_in":
            return actual not in expected

        if op == "is_true":
            return bool(actual)

        if op == "is_false":
            return not bool(actual)

        raise ValueError(f"Unknown filter operator: {operator}")


# ============================================================
# NODE FILTER MANAGER
# ============================================================


class NodeFilterManager:
    """
    Manages filter definitions and logical expressions.

    Independent of TreeManager, TreeNode and database access.

    Predicate creation is delegated to TreeFilterHelper.
    """

    def __init__(self):
        self.filters = {}
        self.expression = None

    def __iter__(self):
        return iter(self.filters.values())

    def __len__(self):
        return len(self.filters)

    # --------------------------------------------------------
    # FILTER MANAGEMENT
    # --------------------------------------------------------

    def add_filter(self, filter_data):

        if not isinstance(filter_data, FilterData):
            raise TypeError("Expected FilterData.")

        if not filter_data.id:
            raise ValueError("Filter ID cannot be empty.")

        if filter_data.id in self.filters:
            raise ValueError(
                f"Filter ID already exists: {filter_data.id}"
            )

        self.filters[filter_data.id] = filter_data

    def get_filter(self, filter_id):
        return self.filters.get(filter_id)

    def get_filters(self):
        return list(self.filters.values())

    def has_filter(self, filter_id):
        return filter_id in self.filters

    def remove_filter(self, filter_id):

        removed = self.filters.pop(filter_id, None)

        if removed is not None:
            # Remove references to deleted filters.
            self.expression = self._remove_expression_filter(
                self.expression,
                filter_id,
            )

        return removed

    def set_id(self, old_id, new_id):

        if old_id not in self.filters:
            raise ValueError(f"Unknown filter: {old_id}")

        if not new_id:
            raise ValueError("Filter ID cannot be empty.")

        if new_id != old_id and new_id in self.filters:
            raise ValueError(
                f"Filter already exists: {new_id}"
            )

        if old_id == new_id:
            return

        item = self.filters.pop(old_id)
        item.id = new_id
        self.filters[new_id] = item

        self.expression = self._replace_expression_filter_id(
            self.expression,
            old_id,
            new_id,
        )

    def clear(self):
        self.filters.clear()
        self.expression = None

    # --------------------------------------------------------
    # EXPRESSION MANAGEMENT
    # --------------------------------------------------------

    def clear_expression(self):
        self.expression = None

    def set_expression(self, expression):

        if expression is not None:
            self._validate_expression(expression)

        self.expression = expression

    def get_expression(self):
        return self.expression

    # --------------------------------------------------------
    # EXPRESSION VALIDATION
    # --------------------------------------------------------

    def _validate_expression(self, expression):

        if isinstance(expression, FilterNode):

            if expression.filter_id not in self.filters:
                raise ValueError(
                    f"Unknown filter ID: {expression.filter_id}"
                )

            return True

        if isinstance(expression, (AndNode, OrNode)):

            if not expression.children:
                raise ValueError("Empty logical expression.")

            for child in expression.children:
                self._validate_expression(child)

            return True

        raise TypeError(
            f"Invalid expression node: "
            f"{type(expression).__name__}"
        )

    # --------------------------------------------------------
    # EXPRESSION MODIFICATION
    # --------------------------------------------------------

    def _replace_expression_filter_id(
        self, expression, old_id, new_id
    ):

        if expression is None:
            return None

        if isinstance(expression, FilterNode):

            if expression.filter_id == old_id:
                return FilterNode(new_id)

            return expression

        if isinstance(expression, (AndNode, OrNode)):

            children = [
                self._replace_expression_filter_id(
                    child, old_id, new_id
                )
                for child in expression.children
            ]

            if isinstance(expression, AndNode):
                return AndNode(children)

            return OrNode(children)

        raise TypeError("Invalid expression.")

    def _remove_expression_filter(self, expression, filter_id):

        if expression is None:
            return None

        if isinstance(expression, FilterNode):

            if expression.filter_id == filter_id:
                return None

            return expression

        if isinstance(expression, (AndNode, OrNode)):

            children = []

            for child in expression.children:

                updated = self._remove_expression_filter(
                    child, filter_id
                )

                if updated is not None:
                    children.append(updated)

            if not children:
                return None

            if len(children) == 1:
                return children[0]

            if isinstance(expression, AndNode):
                return AndNode(children)

            return OrNode(children)

        raise TypeError("Invalid expression.")

    # --------------------------------------------------------
    # MATCHING
    # --------------------------------------------------------

    def _matches_expression(self, node, expression):

        if expression is None:
            return True

        if isinstance(expression, FilterNode):

            node_filter = self.get_filter(
                expression.filter_id
            )

            if node_filter is None:
                return False

            return node_filter.matches(node)

        if isinstance(expression, AndNode):

            return all(
                self._matches_expression(node, child)
                for child in expression.children
            )

        if isinstance(expression, OrNode):

            return any(
                self._matches_expression(node, child)
                for child in expression.children
            )

        raise TypeError("Invalid expression.")

    def matches(self, node):

        return self._matches_expression(
            node,
            self.expression,
        )

    # --------------------------------------------------------
    # SERIALIZATION
    # --------------------------------------------------------

    def to_dict(self):
        return {
            "version": 1,
            "filters": [
                item.to_dict()
                for item in self.filters.values()
            ]
        }

    def load_dict(self, data, predicate_factory=None):
        """
        Restore filter definitions.

        Runtime predicates are reconstructed by the helper.
        Existing filters are replaced only after successful loading.
        """
        if not isinstance(data, dict):
            raise TypeError("Invalid filter configuration.")

        if data.get("version", 1) != 1:
            raise ValueError("Unsupported filter configuration version.")

        definitions = data.get("filters")

        if not isinstance(definitions, list):
            raise ValueError("Invalid filter definitions.")

        restored = {}

        for definition in definitions:

            item = FilterData.from_dict(definition)

            if item.id in restored:
                raise ValueError(
                    f"Duplicate filter ID: {item.id}"
                )

            # Reconstruct runtime predicate
            if predicate_factory is not None:
                item.predicate = predicate_factory(item)

            if item.predicate is None:
                raise ValueError(
                    f"Filter '{item.id}' has no predicate."
                )

            restored[item.id] = item

        # Replace only after successful restoration
        self.filters = restored
        self.expression = None      

    def get_used_filter_types(self):
        """Return filter types currently registered."""
        return sorted({
            item.filter_type
            for item in self.filters.values()
            if item.filter_type
        })


# ============================================================
# TREE FILTER HELPER
# ============================================================
class TreeFilterHelper:

    OPERATORS = {
        "contains",
        "not_contains",
        "equals",
        "not_equals",
        "startswith",
        "endswith",
        "glob",
        "regex",
        "gt",
        "gte",
        "lt",
        "lte",
        "is_empty",
        "is_not_empty",
    }

    def __init__(
        self,
        tree_manager:TreeManager=None,
        filter_manager=None,
    ):
        self.tree_manager = tree_manager

        self.filters = (
            filter_manager
            if filter_manager is not None
            else NodeFilterManager()
        )

        self.resolver = TreeFieldResolver()

        # Original visibility state before filtering.
        self._visibility_baseline = {}

        # Track whether filters are currently applied.
        self._active = False

        # apply definitions
        self.do_not_apply_to_nodes_type=["dir"]
        self.default_hidden_ids=[]

    def set_tree_manager(self, tree_manager):
        self.tree_manager = tree_manager
    
    def set_not_apply_i_am(self,not_apply_to_i_am:list[str])->list[str]:
        if isinstance(not_apply_to_i_am,list):
            self.do_not_apply_to_nodes_type=not_apply_to_i_am

    # ---------------------------------------------------------
    # FILTER TYPE ACCESS
    # ---------------------------------------------------------

    def get_filter_types(self):
        return self.filters.get_filter_types()
    

    def get_predicate(self, filter_data):

        if filter_data.filter_type != "field":
            raise ValueError(
                f"Unsupported filter type: {filter_data.filter_type}"
            )

        field = filter_data.field
        operator = filter_data.operator

        if not field:
            raise ValueError("Filter field cannot be empty.")

        if operator not in self.OPERATORS:
            raise ValueError(
                f"Unsupported operator: {operator}"
            )

        return lambda node, value: self._match_field(
            node,
            {
                "field": field,
                "operator": operator,
                "value": value,
            }
        )

    # ---------------------------------------------------------
    # NODE EVALUATION
    # ---------------------------------------------------------

    def matches(self, node):
        if node is None:
            return False

        return self.filters.matches(node)

    def apply_single_node(self, node: TreeNode, recursive=True):
        """
        Apply filters to a subtree.
        Returns changed node IDs and match results.
        """

        if node is None:
            return [], {}

        changed = []
        results = {}

        def visit(current):

            # First process descendants.
            if recursive:
                for child in current.children:
                    visit(child)

            # Then evaluate this node.
            self._apply_filter_to_node(
                current,
                results,
                changed,
            )

        visit(node)

        return changed, results
    
    def _apply_filter_to_node(self, node:TreeNode, results:dict, changed:list):
        if node is None:
            return
        if not node.loaded:
            return
        if node.hidden is None:
            return
        if node.i_am != "file":
            if node.i_am in self.do_not_apply_to_nodes_type:
                return
            if node.id in self.default_hidden_ids:
                return
            # if self.tree_manager.has_visible_descendants(node):
            #     return
            if self.tree_manager.has_descendant_by_attribute(
                node, "loaded", False
            ):
                return
        self._remember_visibility(node)

        matched = self.matches(node)
        results[node.id] = matched
        old_hidden = node.hidden

        # apply 
        hidden = not results[node.id]
        self.tree_manager.set_node_attribute(
            node.id,
            "hidden",
            hidden,
        )

        self._update_visibility(node, matched)

        if old_hidden != node.hidden:
            changed.append(node.id)
    
    def apply_incremental(self, node):
        if node is None:
            return [], {}
        changed, results = self.apply_single_node(node)
        # Recalculate ancestors without traversing their children.
        parent = node.parent

        while parent is not None:
            self._apply_filter_to_node(
                parent,
                results,
                changed,
            )
            parent = parent.parent
        return changed, results

    # def apply_single_node(self, node:TreeNode, recursive=True):
    #     if node is None:
    #         return False
    #     if node.i_am != "file":
    #         if recursive:
    #             for child in node.children:
    #                 self.apply_single_node(child, recursive=True)
    #         if not node.loaded:
    #             return False
    #         if node.hidden is None:
    #             return False
    #         if node.i_am in self.do_not_apply_to_nodes_type:
    #             return False
    #         if node.id in self.default_hidden_ids:
    #             return False
    #         if self.tree_manager.has_visible_descendants(node):
    #             return False
    #         if self.tree_manager.has_descendant_by_attribute(node, "loaded", False):
    #             return False
        
    #     matched = self.matches(node)
    #     self._update_visibility(node, matched)

    #     return matched

    # ---------------------------------------------------------
    # BASELINE
    # ---------------------------------------------------------

    def _remember_visibility(self, node):

        if node.id not in self._visibility_baseline:
            self._visibility_baseline[node.id] = node.hidden

    # ---------------------------------------------------------
    # VISIBILITY
    # ---------------------------------------------------------

    def _update_visibility(self, node, matched):
        if node.hidden is None:
            return
        self._remember_visibility(node)
        original = self._visibility_baseline[node.id]
        # A filter may hide a node.
        # A successful match restores its original visibility.
        value = True if not matched else original

        self.tree_manager.set_node_attribute(
            node.id,
            "hidden",
            value,
        )

    # ---------------------------------------------------------
    # APPLY
    # ---------------------------------------------------------

    def apply_all(self):
        """
        Apply active filters to all currently loaded nodes.

        Does not trigger lazy loading.
        Does not expand nodes.
        Does not modify locked or selected.
        """

        if self.tree_manager is None:
            raise RuntimeError("TreeManager is required.")

        nodes:list[TreeNode] = list(self.tree_manager.get_loaded_nodes())

        # No expression means restore previous visibility.
        if self.filters.get_expression() is None:
            self.clear()
            return [],{}

        self._active = True

        results = {}
        hidden_list=[]

        for node in nodes:

            # Remember original visibility before filtering.
            self._remember_visibility(node)

            # Evaluate the node.
            matched = self.matches(node)
            results[node.id] = matched
        
        has_chidren:list[TreeNode]=[]
        for node in nodes:
            if not node.loaded:
                continue
            # Placeholder nodes are not modified.
            if node.hidden is None:
                continue
            if node.i_am != "file":
                # Keep containers as directories visible for extension filters.
                # More generally, filter definitions can decide
                # whether a particular node type is applicable.
                if node.i_am in self.do_not_apply_to_nodes_type:
                    continue
                if node.id in self.default_hidden_ids:
                    continue
                if node.child_count()>0:
                    has_chidren.append(node)
                    continue
            # apply 
            hidden = not results[node.id]
            self.tree_manager.set_node_attribute(
                node.id,
                "hidden",
                hidden,
            )   
            if hidden:
                hidden_list.append(node.id)

        for node in has_chidren:
            # if not node.loaded:
            #     continue
            # if node.hidden is None:
            #     continue
            # if node.i_am in self.do_not_apply_to_nodes_type:
            #     continue
            # if node.id in self.default_hidden_ids:
            #     continue
            if self.tree_manager.has_descendant_by_attribute(node,"loaded",False):
            # unloaded_list=self.tree_manager.get_children_by_attribute(node,"loaded",False)
            # if len(unloaded_list)>0:
                continue

            visible_files = False
            file_list=self.tree_manager.get_children_by_attribute(node,"i_am","file")
            for file_node in file_list:
                if file_node.hidden == False:
                    visible_files = True
            if visible_files:
                continue
            # apply 
            hidden = not results[node.id]
            self.tree_manager.set_node_attribute(
                node.id,
                "hidden",
                hidden,
            )   
            if hidden:
                hidden_list.append(node.id)
        return hidden_list, results

    # ---------------------------------------------------------
    # PUBLIC APPLY
    # ---------------------------------------------------------
    def apply_filters(self):
        return self.apply_all()

    # ---------------------------------------------------------
    # CLEAR
    # ---------------------------------------------------------

    def clear(self):
        """
        Restore original visibility states.

        Does not modify locked or selected.
        """
        if self.tree_manager is None:
            return [],{}
        
        for node in list(self.tree_manager.get_loaded_nodes()):
            if node.hidden is None:
                continue
            if node.hidden == False:
                continue
            self.tree_manager.set_node_attribute(
                node.id,
                "hidden",
                False)

        # for node in list(self.tree_manager.get_loaded_nodes()):

        #     if node.id not in self._visibility_baseline:
        #         continue

        #     self.tree_manager.set_node_attribute(
        #         node.id,
        #         "hidden",
        #         self._visibility_baseline[node.id],
        #     )
        self._visibility_baseline.clear()
        self._active = False
        return [],{}

    # ---------------------------------------------------------
    # REAPPLY
    # ---------------------------------------------------------

    def reapply(self):
        """
        Reapply after expression changes or lazy loading.
        """
        if not self._active:
            return [],{}
        return self.apply_all()
    

    def _match_field(self, node, config):

        field = config["field"]
        operator = config["operator"]
        target = config.get("value")

        actual = self.resolver.resolve(node, field)

        if operator == "is_empty":
            return actual is None or actual == ""

        if operator == "is_not_empty":
            return actual is not None and actual != ""

        if actual is None:
            return operator == "not_equals"

        actual_text = str(actual)
        target_text = str(target)

        if operator == "contains":
            return target_text.casefold() in actual_text.casefold()

        if operator == "not_contains":
            return target_text.casefold() not in actual_text.casefold()

        if operator == "equals":
            return actual_text.casefold() == target_text.casefold()

        if operator == "not_equals":
            return actual_text.casefold() != target_text.casefold()

        if operator == "startswith":
            return actual_text.casefold().startswith(target_text.casefold())

        if operator == "endswith":
            return actual_text.casefold().endswith(target_text.casefold())

        if operator == "glob":
            import fnmatch
            return fnmatch.fnmatchcase(
                actual_text.casefold(),
                target_text.casefold(),
            )

        if operator == "regex":
            import re
            return re.search(
                target_text,
                actual_text,
                re.IGNORECASE,
            ) is not None

        if operator in ("gt", "gte", "lt", "lte"):

            try:
                actual_number = float(actual)
                target_number = float(target)
            except (TypeError, ValueError):
                return False

            comparisons = {
                "gt": actual_number > target_number,
                "gte": actual_number >= target_number,
                "lt": actual_number < target_number,
                "lte": actual_number <= target_number,
            }

            return comparisons[operator]

        raise ValueError(f"Unknown operator: {operator}")
    
