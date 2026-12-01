# image_mixin.py
import weakref

from ui_helpers import ImageLoaderThread
from ui_components import ModelCard


class ImageMixin:
    def _start_card_image_load(self, card, image_url, headers):
        request_id = object()
        targets = getattr(self, '_card_image_request_targets', None)
        if targets is None:
            targets = self._card_image_request_targets = {}
        targets[request_id] = weakref.ref(card)
        card.destroyed.connect(
            lambda _object=None, key=request_id: targets.pop(key, None)
        )
        thread = ImageLoaderThread(image_url, request_id, headers=headers)
        thread.image_loaded.connect(self.set_card_image)
        thread.start()
        self.image_loader_threads.append(thread)

    def load_model_image(self, card, image_url):
        headers = self.api.headers if hasattr(self, 'api') else None
        generation = int(getattr(self, '_ui_generation', 0))
        try:
            setattr(card, '_expected_image_url', image_url)
            setattr(card, '_image_request_generation', generation)
        except Exception:
            pass
        self._start_card_image_load(card, image_url, headers)

    def set_card_image(self, url, data_bytes, request_id):
        try:
            target_ref = getattr(self, '_card_image_request_targets', {}).pop(
                request_id, None
            )
            card = target_ref() if target_ref else None
            if card is None:
                return

            try:
                req_generation = int(getattr(card, '_image_request_generation', 0))
                current_generation = int(getattr(self, '_ui_generation', 0))
                if req_generation != current_generation:
                    return
            except Exception:
                pass

            try:
                expected = getattr(card, '_expected_image_url', None)
                if expected and url != expected:
                    return
            except Exception:
                pass

            if isinstance(card, ModelCard) and isinstance(data_bytes, (bytes, bytearray)):
                b = bytes(data_bytes)
                if b[:6] in (b'GIF87a', b'GIF89a'):
                    tried = self.card_image_attempts.setdefault(id(card), set())
                    candidates = []
                    mdl = getattr(card, 'model_data', {}) or {}

                    def _is_video(u):
                        if not u or not isinstance(u, str):
                            return False
                        low = u.lower()
                        for ext in ('.mp4', '.webm', '.mov', '.mkv', '.avi'):
                            if low.endswith(ext) or ext in low:
                                return True
                        return False

                    images = mdl.get('images') or []
                    if not images:
                        versions = mdl.get('modelVersions') or mdl.get('versions') or []
                        if versions and isinstance(versions[0], dict):
                            images = versions[0].get('images') or []
                    for img in images:
                        if isinstance(img, dict):
                            cand = img.get('url') or img.get('thumbnail')
                        else:
                            cand = str(img)
                        if cand and (not _is_video(cand)) and cand not in tried:
                            candidates.append(cand)

                    for cand in candidates:
                        try:
                            tried.add(cand)
                            headers = self.api.headers if hasattr(self, 'api') else None
                            try:
                                setattr(card, '_expected_image_url', cand)
                                setattr(card, '_image_request_generation', int(getattr(self, '_ui_generation', 0)))
                            except Exception:
                                pass
                            self._start_card_image_load(card, cand, headers)
                            return
                        except Exception:
                            continue

                    return

                card.set_image_from_bytes(b)
                return

            if isinstance(card, ModelCard):
                card.set_image(data_bytes)
        except Exception:
            pass
