from dataclasses import dataclass
from typing import Any, Callable, Optional, Tuple


Predicate = Callable[[Any], bool]


@dataclass(frozen=True)
class ActiveFilters:
    query: str
    types: Optional[Tuple[str, ...]]
    bases: Optional[Tuple[str, ...]]
    tags: Optional[Tuple[str, ...]]
    sort: Any
    predicates: Tuple[Predicate, ...]
    type_labels: Tuple[str, ...]
    base_labels: Tuple[str, ...]
    tag_labels: Tuple[str, ...]

    def matches(self, model_data):
        return all(predicate(model_data) for predicate in self.predicates)

    def describe(self):
        rows = (
            ('name', self.query or None, lambda query: (f"'{query}'",)),
            ('type', self.types, lambda _: self.type_labels),
            ('base', self.bases, lambda _: self.base_labels),
            ('tag', self.tags, lambda _: self.tag_labels),
        )
        return [
            f"{label}: {', '.join(labels_getter(selection)) or 'none'}"
            for label, selection, labels_getter in rows
            if selection is not None
        ]
