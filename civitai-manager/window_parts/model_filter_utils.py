from dataclasses import dataclass
from functools import wraps
from typing import Any, Callable, Dict, List, Tuple


TYPE_ALIASES = {
    'LORA': 'LORA',
    'LoRA': 'LORA',
    'Embeddings': 'TextualInversion',
    'TextualInversion': 'TextualInversion',
    'Hypernetwork': 'Hypernetwork',
    'Checkpoint': 'Checkpoint',
    'AestheticGradient': 'AestheticGradient',
    'Aesthetic': 'AestheticGradient',
    'Textures': 'Textures',
}

BASE_MODEL_RULES = (
    ('sd 1.5', ('sd1.5', 'sd 1.5')),
    ('sdxl', ('sdxl',)),
    ('illustrious', ('illustrious',)),
    ('pony', ('pony',)),
    ('noobai', ('noobai', 'nai')),
)


def safe(fallback):
    def decorate(function):
        @wraps(function)
        def wrapped(*args, **kwargs):
            try:
                return function(*args, **kwargs)
            except Exception:
                return fallback(*args, **kwargs) if callable(fallback) else fallback

        return wrapped

    return decorate


def _first_non_empty(data, *keys):
    for key in keys:
        value = data.get(key)
        if value:
            return value
    return None


@safe(lambda item, missing: missing)
def _created_at(item, missing):
    _, model_data = item
    return _first_non_empty(
        model_data, 'createdAt', 'created_at', '_downloaded_at'
    ) or missing


@dataclass(frozen=True)
class SortStrategy:
    label: str
    key: Callable
    reverse: bool = False

    def sort(self, models):
        return sorted(models, key=self.key, reverse=self.reverse)


SORT_STRATEGIES = {
    'newest': SortStrategy(
        'Newest', lambda item: _created_at(item, '1970-01-01'), reverse=True
    ),
    'oldest': SortStrategy(
        'Oldest', lambda item: _created_at(item, '9999-12-31')
    ),
    'title': SortStrategy(
        'Title Name', lambda item: (item[1].get('name') or '').lower()
    ),
}


class ModelFilterUtils:
    @staticmethod
    @safe('')
    def get_model_type(model_data: Dict[str, Any]) -> str:
        return _first_non_empty(
            model_data, 'type', 'modelType', 'model_type'
        ) or ''

    @staticmethod
    @safe(True)
    def matches_model_type(model_type: str, filter_type: str) -> bool:
        if not filter_type:
            return True
        if not model_type:
            return False

        normalized_model_type = TYPE_ALIASES.get(model_type, model_type)
        return normalized_model_type == filter_type

    @staticmethod
    @safe('')
    def get_base_model(model_data: Dict[str, Any]) -> str:
        base_model = _first_non_empty(model_data, 'baseModel')
        if base_model:
            return str(base_model)

        versions = _first_non_empty(model_data, 'modelVersions', 'versions') or []
        if versions and isinstance(versions[0], dict):
            base_model = _first_non_empty(versions[0], 'baseModel', 'base_model')
            if base_model:
                return str(base_model)

        return ''

    @staticmethod
    @safe(True)
    def matches_base_model(model_base: str, filter_base: str) -> bool:
        if not filter_base:
            return True
        if not model_base:
            return False

        model_base_lower = model_base.lower()
        filter_base_lower = filter_base.lower()

        return model_base_lower == filter_base_lower or any(
            filter_keyword in filter_base_lower
            and any(model_keyword in model_base_lower for model_keyword in model_keywords)
            for filter_keyword, model_keywords in BASE_MODEL_RULES
        )

    @staticmethod
    @safe(False)
    def has_tag(model_data: Dict[str, Any], target_tag: str) -> bool:
        if not target_tag or target_tag.lower() in ['all tags', 'all']:
            return True

        main_tag = model_data.get('main_tag')
        return bool(main_tag and main_tag.lower() == target_tag.lower())

    @staticmethod
    @safe(lambda models_list, sort_type: models_list)
    def sort_downloaded_models(models_list: List[Tuple], sort_type: str) -> List[Tuple]:
        strategy = SORT_STRATEGIES.get(sort_type or 'newest')
        return strategy.sort(models_list) if strategy else models_list
