"""Model metadata shared by both explorer layouts."""


def model_type(model):
    value = model.get('type') or model.get('modelType') or model.get('model_type') or 'Unknown'
    return {'LORA': 'LoRA', 'Embeddings': 'Embedding', 'TextualInversion': 'Textual Inversion',
            'Aesthetic': 'Aesthetic Gradient'}.get(value, str(value))


def base_model(model):
    versions = model.get('modelVersions') or model.get('versions') or []
    first = versions[0] if versions and isinstance(versions[0], dict) else {}
    return (model.get('baseModel') or model.get('base_model')
            or first.get('baseModel') or first.get('base_model') or '')


def primary_tag(model, settings):
    tag = model.get('main_tag')
    return (settings.resolve_main_tag(tag) if tag else settings.select_main_tag(model.get('tags'))) or 'General'
