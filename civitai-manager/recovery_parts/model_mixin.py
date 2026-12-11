"""Model discovery and lookup methods for recovery workers."""
import hashlib
import os
import requests

"""RecoveryModelMixin methods for model recovery."""

class RecoveryModelMixin:
    def find_model_files(self):
        """Find supported model files across the configured download folders."""
        model_files = []
        seen_paths = set()
        supported_extensions = {'.safetensors', '.ckpt', '.pt', '.pth', '.bin'}

        for download_folder in self.download_folders:
            for root, dirs, files in os.walk(download_folder):
                for file in files:
                    if not any(file.lower().endswith(ext) for ext in supported_extensions):
                        continue
                    file_path = os.path.join(root, file)
                    normalized_path = os.path.normcase(os.path.abspath(file_path))
                    if normalized_path not in seen_paths:
                        seen_paths.add(normalized_path)
                        model_files.append(file_path)

        return model_files
    def get_primary_tag_from_hierarchy(self, model_data):
        """Determine primary tag using the tag hierarchy from settings"""
        try:
            tags = model_data.get('tags') or []
            if not tags:
                return None
                
            # Build normalized list of tag names
            names = []
            for t in tags:
                if isinstance(t, dict):
                    n = t.get('name') or ''
                else:
                    n = str(t or '')
                if n:
                    names.append(n)
            
            if not names:
                return None
                
            # Get user-configured priority tags from settings
            try:
                if self.settings_manager:
                    pri_raw = self.settings_manager.get('priority_tags', '') or ''
                    priority = [p.strip().lower() for p in pri_raw.split(',') if p.strip()]
                    if not priority:
                        priority = ['meme','concept','character','style','clothing','pose']
                else:
                    priority = ['meme','concept','character','style','clothing','pose']
            except Exception:
                priority = ['meme','concept','character','style','clothing','pose']
                
            # Create case-insensitive mapping while preserving original casing
            lower_map = {n.lower(): n for n in names}
            
            # Find the first priority tag that exists in the model
            chosen = None
            for p in priority:
                if p in lower_map:
                    chosen = lower_map[p]
                    break
                    
            # Fallback to first tag if no priority tag matches
            if not chosen and names:
                chosen = names[0]
                
            print(f"[DEBUG] Tag selection - Available tags: {names}, Priority order: {priority}, Chosen: {chosen}")
            return chosen
            
        except Exception as e:
            print(f"[DEBUG] Error determining primary tag: {e}")
            return None
    def calculate_sha256(self, file_path):
        """Calculate SHA256 hash of a file"""
        try:
            hash_sha256 = hashlib.sha256()
            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    if self.is_cancelled:
                        return None
                    hash_sha256.update(chunk)
            return hash_sha256.hexdigest().upper()
        except Exception as e:
            return None
    def check_api_status(self):
        """Check if CivitAI API is accessible"""
        try:
            self.api.search_models(limit=1, timeout=10)
            return True
        except Exception:
            return False
    def query_model_by_hash(self, file_hash):
        """Query CivitAI API for model by hash"""
        try:
            data = self.api.get_model_version_by_hash(file_hash, timeout=15)
            print(f"[DEBUG] API Response: Found model '{data.get('model', {}).get('name', 'Unknown')}'")
            return data
        except requests.exceptions.HTTPError as e:
            if e.response is not None and e.response.status_code == 404:
                print("[DEBUG] API Response: Hash not found in CivitAI database")
                return None
            print(f"[DEBUG] API Query Exception: {e}")
            raise Exception(f"API query failed: {str(e)}") from e
        except Exception as e:
            print(f"[DEBUG] API Query Exception: {e}")
            raise Exception(f"API query failed: {str(e)}") from e
