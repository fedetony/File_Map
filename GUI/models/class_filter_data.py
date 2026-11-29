from dataclasses import dataclass
from typing import Any, Callable

from controllers.class_tree_node_manager import TreeNode


@dataclass
class FilterData:

    # Identity
    id: str
    name: str

    # Filter definition
    filter_type: str
    value: Any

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

    # ---------------------------------------------------------
    # VALUE
    # ---------------------------------------------------------

    def set_value(self, value: Any):
        """Set filter value, optionally passing through validator."""

        if self.validator is not None:
            value = self.validator(value)

        self.value = value

    # ---------------------------------------------------------
    # MATCHING
    # ---------------------------------------------------------

    def matches(self, node: TreeNode) -> bool:
        """Return True if node passes this filter."""

        if not self.enabled:
            return True

        if self.predicate is None:
            raise ValueError(
                f"Filter {self.id!r} has no predicate."
            )

        return bool(self.predicate(node, self.value))

    # ---------------------------------------------------------
    # DISPLAY
    # ---------------------------------------------------------

    def display_value(self) -> str:
        """Return value formatted for GUI display."""

        if self.formatter is not None:
            return self.formatter(self.value)

        return str(self.value)