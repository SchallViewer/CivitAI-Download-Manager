"""Image recovery and export methods for recovery workers."""
import json
import os
import tempfile
from datetime import datetime

import requests

from image_storage import MAX_IMAGES_PER_MODEL, get_model_images_dir
from .image_utils import _process_and_write_image_bytes

class RecoveryImageMixin:
    def export_html_visualizer(self, results_data):
        """Export recovery results as an interactive HTML visualizer"""
        try:
            # Get the directory where this script is located
            script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            managers_dir = os.path.join(script_dir, 'managers')
            
            # Paths to template files
            html_template_path = os.path.join(managers_dir, 'recovery_visualizer.html')
            css_path = os.path.join(managers_dir, 'styles', 'recovery_visualizer.css')
            js_path = os.path.join(managers_dir, 'scripts', 'recovery_visualizer.js')
            
            # Check if template files exist
            if not all(os.path.exists(p) for p in [html_template_path, css_path, js_path]):
                print("Warning: HTML template files not found, skipping HTML export")
                return None
            
            # Read template files
            with open(html_template_path, 'r', encoding='utf-8') as f:
                html_content = f.read()
            
            with open(css_path, 'r', encoding='utf-8') as f:
                css_content = f.read()
            
            with open(js_path, 'r', encoding='utf-8') as f:
                js_content = f.read()
            
            # Process results data for HTML export
            processed_results = []
            total_size = 0
            
            for result in results_data.get('results', []):
                # Extract file size from filename if available
                file_path = result.get('filename', '')
                file_size = 0
                
                try:
                    if os.path.exists(file_path):
                        file_size = os.path.getsize(file_path)
                        total_size += file_size
                except Exception:
                    pass
                
                processed_result = {
                    'filename': os.path.basename(result.get('filename', 'Unknown')),
                    'filepath': result.get('filename', 'Unknown'),
                    'status': result.get('status', 'Unknown'),
                    'size': file_size,
                    'details': result.get('details', 'No details available'),
                    'modelId': result.get('model_id'),
                    'versionId': result.get('version_id'),
                    'modelName': result.get('model_name'),
                    'duplicate_files': result.get('duplicate_files', [])  # Include duplicate files info
                }
                processed_results.append(processed_result)
            
            # Add duplicate files to results (enhance duplicate detection)
            duplicate_hash_map = {}
            
            # First, build a map of hash to all files with that hash
            for dup_file in results_data.get('duplicate_files', []):
                try:
                    file_hash = self.calculate_sha256(dup_file)
                    if file_hash:
                        if file_hash not in duplicate_hash_map:
                            duplicate_hash_map[file_hash] = []
                        duplicate_hash_map[file_hash].append(dup_file)
                except Exception:
                    pass
            
            # Now process each duplicate file with enhanced details
            for dup_file in results_data.get('duplicate_files', []):
                try:
                    file_size = os.path.getsize(dup_file) if os.path.exists(dup_file) else 0
                    total_size += file_size
                    
                    # Find other files with the same hash
                    try:
                        file_hash = self.calculate_sha256(dup_file)
                        other_files = []
                        if file_hash and file_hash in duplicate_hash_map:
                            other_files = [f for f in duplicate_hash_map[file_hash] if f != dup_file]
                    except Exception:
                        other_files = []
                    
                    other_filenames = [os.path.basename(f) for f in other_files]
                    
                    if other_filenames:
                        details = f'Duplicate file found. Same hash as: {", ".join(other_filenames)}'
                    else:
                        details = 'Duplicate file found in download directory'
                    
                except Exception:
                    file_size = 0
                    other_files = []
                    details = 'Duplicate file found in download directory'

                processed_results.append({
                    'filename': os.path.basename(dup_file),
                    'filepath': dup_file,
                    'status': 'Duplicate',
                    'size': file_size,
                    'details': details,
                    'modelId': None,
                    'versionId': None,
                    'modelName': None,
                    'duplicate_files': other_files  # Include list of files with same hash
                })            # Prepare statistics
            statistics = {
                'successful': results_data.get('successful', 0),
                'failed': results_data.get('failed', 0),
                'skipped': results_data.get('skipped', 0),
                'duplicates': results_data.get('duplicates', 0),
                'total': len(processed_results),
                'totalSize': total_size,
                'timestamp': datetime.now().isoformat()
            }
            
            # Create data payload for JavaScript
            recovery_data = {
                'results': processed_results,
                'statistics': statistics
            }
            
            # Create self-contained HTML file
            standalone_html = html_content.replace(
                '<link rel="stylesheet" href="styles/recovery_visualizer.css">',
                f'<style>{css_content}</style>'
            ).replace(
                '<script src="scripts/recovery_visualizer.js"></script>',
                f'<script>{js_content}</script>'
            )
            
            # Inject data into HTML
            data_script = f"""
            <script>
                window.recoveryData = {json.dumps(recovery_data, indent=2)};
            </script>
            """
            
            # Insert data script before closing body tag
            standalone_html = standalone_html.replace('</body>', f'{data_script}</body>')
            
            # Create output file in temp directory
            output_dir = tempfile.gettempdir()
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = os.path.join(output_dir, f'civitai_recovery_results_{timestamp}.html')
            
            # Write the HTML file
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(standalone_html)
            
            print(f"HTML visualizer exported to: {output_file}")
            return output_file
            
        except Exception as e:
            print(f"Failed to export HTML visualizer: {e}")
            return None
    def download_images(self, model_data, version_data, model_id, version_id):
        """Download and save model images"""
        try:
            images = []
            
            # Get images from model data
            model_images = model_data.get('images', [])[:5]  # Limit to 5 images
            
            # Get images from version data  
            version_images = version_data.get('images', [])[:5]
            
            # Combine and deduplicate
            all_images = model_images + version_images
            seen_urls = set()
            unique_images = []
            for img in all_images:
                url = img.get('url')
                if url and url not in seen_urls:
                    seen_urls.add(url)
                    unique_images.append(img)
                    if len(unique_images) >= 5:
                        break
            
            model_name = model_data.get('name', 'Unknown')
            model_images_dir = get_model_images_dir(model_name, model_id)
            
            print(f"[DEBUG] Found {len(unique_images)} unique images to download")
            print(f"[DEBUG] Images will be saved to: {model_images_dir}")
            
            if unique_images:
                os.makedirs(model_images_dir, exist_ok=True)
                print(f"[DEBUG] Created image directory: {model_images_dir}")
                
            existing_images = self.db_manager.get_version_images(version_id)
            existing_by_position = {}
            for existing in existing_images:
                existing_by_position.setdefault(int(existing["position"]), existing)

            for i, img in enumerate(unique_images):
                if self.is_cancelled:
                    break

                existing = existing_by_position.get(i)
                if existing and existing.get('local_path') and os.path.isfile(existing['local_path']):
                    continue
                if existing is None and len(existing_images) >= MAX_IMAGES_PER_MODEL:
                    print(f"[DEBUG] Skipping image at position {i}; version image limit reached")
                    continue
                    
                try:
                    url = img.get('url')
                    if not url:
                        print(f"[DEBUG] Skipping image {i} - no URL")
                        continue
                        
                    print(f"[DEBUG] Downloading image {i+1}/{len(unique_images)}: {url}")
                    response = requests.get(url, timeout=15)
                    response.raise_for_status()
                    
                    # Determine file extension
                    content_type = response.headers.get('content-type', '')
                    if 'jpeg' in content_type or 'jpg' in content_type:
                        ext = '.jpg'
                    elif 'png' in content_type:
                        ext = '.png'
                    elif 'webp' in content_type:
                        ext = '.webp'
                    elif 'gif' in content_type:
                        ext = '.gif'
                    else:
                        ext = '.jpg'  # Default
                    
                    image_filename = f"image_{i}{ext}"
                    image_path = os.path.join(model_images_dir, image_filename)
                    
                    # Process and save image with size limits and metadata stripping
                    print(f"[DEBUG] Processing and saving image: {image_filename}")
                    _process_and_write_image_bytes(response.content, image_path, ext)
                    
                    # store_image updates this position if recovery has already stored it.
                    saved = self.db_manager.store_image(
                        model_id=model_id,
                        version_id=version_id, 
                        url=url,
                        local_path=image_path,
                        position=i,
                        is_gif=ext == '.gif',
                        auto_commit=False
                    )
                    if not saved:
                        try:
                            os.remove(image_path)
                        except OSError:
                            pass
                        print(f"[DEBUG] Failed to store recovered image at position {i}")
                        continue
                    
                    images.append(image_path)
                    if existing is None:
                        existing_images.append({
                            "id": None,
                            "position": i,
                            "local_path": image_path,
                        })
                        existing_by_position[i] = existing_images[-1]
                    
                except Exception as e:
                    print(f"Failed to download image {url}: {e}")
                    continue
                    
            return images
            
        except Exception as e:
            print(f"Failed to download images: {e}")
            return []
    def recover_missing_images(self, file_hash):
        """Recover previews only when this scanned model has no available local previews."""
        record = self.db_manager.get_download_record_by_hash(file_hash)
        if not record:
            return "Registered model details unavailable; preview recovery skipped"

        image_paths = record.get('images', [])
        if image_paths and all(os.path.isfile(path) for path in image_paths):
            return "Preview images already available"

        version_data = self.query_model_by_hash(file_hash)
        if not version_data:
            return "No preview metadata found on CivitAI"

        model_id = record.get('model_id') or version_data.get('modelId')
        version_id = record.get('version_id') or version_data.get('id')
        if not model_id or not version_id:
            return "Preview metadata is missing model or version identifiers"

        model_data = record.get('model_metadata') or version_data.get('model') or {}
        model_data.setdefault('id', model_id)
        if not model_data.get('name'):
            model_data = self.api.get_model_details(model_id, timeout=15)

        images = self.download_images(model_data, version_data, model_id, version_id)
        return f"Recovered {len(images)} preview image(s)"
