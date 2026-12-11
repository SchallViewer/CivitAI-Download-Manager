import logging


LOGGER = logging.getLogger(__name__)


def aggregate_downloaded(items, get_versions):
    """Aggregate downloaded rows by model while retaining downloaded-version details."""
    aggregated = {}

    for item in items:
        model_data = dict(item.get('metadata') or {})
        if item.get('model_id') and not model_data.get('id'):
            model_data['id'] = item.get('model_id')
        if item.get('model_name') and not model_data.get('name'):
            model_data['name'] = item.get('model_name')

        model_id = item.get('model_id') or model_data.get('id')
        key = f"m_{model_id}" if model_id is not None else f"db_{item.get('id')}"
        downloaded_at = item.get('download_date')

        if key not in aggregated:
            model = dict(model_data)
            if model_id and 'modelVersions' not in model and get_versions:
                try:
                    model['modelVersions'] = get_versions(model_id)
                except Exception:
                    LOGGER.exception("Could not load versions for model %s", model_id)

            model['_db_id'] = item.get('id')
            model['_downloaded_at'] = downloaded_at
            model['_downloaded_versions'] = (
                [item.get('version_id')] if item.get('version_id') else []
            )
            model['_images'] = item.get('images') or []
            model['main_tag'] = item.get('main_tag')
            aggregated[key] = model
            continue

        model = aggregated[key]
        existing_downloaded_at = model.get('_downloaded_at')
        if downloaded_at and (
            not existing_downloaded_at or downloaded_at > existing_downloaded_at
        ):
            model['_downloaded_at'] = downloaded_at

        if item.get('version_id'):
            model['_downloaded_versions'].append(item.get('version_id'))
        for image in item.get('images') or []:
            if image not in model['_images']:
                model['_images'].append(image)
        if item.get('main_tag') and not model.get('main_tag'):
            model['main_tag'] = item.get('main_tag')

    return aggregated
