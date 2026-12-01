import os
import re


MAX_IMAGES_PER_MODEL = 10
IMAGES_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images")


def get_model_images_dir(model_name, model_id):
    safe_name = re.sub(
        r'[<>:"/\\|?*\x00-\x1f]',
        "_",
        str(model_name or "Unknown"),
    )
    safe_name = re.sub(r"\s+", "_", safe_name).strip(" ._")
    safe_name = safe_name[:150].rstrip(" ._") or "Unknown"
    safe_id = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(model_id or "unknown"))
    return os.path.join(IMAGES_ROOT, f"{safe_name}_{safe_id}")
