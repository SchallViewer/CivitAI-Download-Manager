import json
import os
from image_storage import MAX_IMAGES_PER_MODEL
from .db_normalization import (
    load_version_payload,
    normalize_key,
    normalize_tags,
    upsert_files,
    upsert_model,
    upsert_version,
)


class DatabaseModelsMixin:
    def is_model_name_available(self, name, model_id=None):
        key = normalize_key(name)
        if not key:
            return False
        with self._lock:
            rows = self.conn.execute(
                "SELECT model_id, name FROM models WHERE name IS NOT NULL"
            ).fetchall()
        return not any(
            str(existing_id) != str(model_id) and normalize_key(existing_name) == key
            for existing_id, existing_name in rows
        )

    def rename_model(self, model_id, name):
        name = str(name or "").strip()
        key = normalize_key(name)
        if not model_id or not key:
            return False, "A model name is required."
        try:
            with self._lock:
                cursor = self.conn.cursor()
                rows = cursor.execute(
                    "SELECT model_id, name FROM models WHERE name IS NOT NULL"
                ).fetchall()
                if any(
                    str(existing_id) != str(model_id) and normalize_key(existing_name) == key
                    for existing_id, existing_name in rows
                ):
                    return False, "That model name is already in use."
                cursor.execute(
                    "UPDATE models SET name=? WHERE model_id=?",
                    (name, model_id),
                )
                if cursor.rowcount == 0:
                    return False, "The model is not saved in the database."
                cursor.execute(
                    "UPDATE downloads SET model_name=? WHERE model_id=?",
                    (name, model_id),
                )
                self.conn.commit()
            return True, None
        except Exception as e:
            self.conn.rollback()
            return False, str(e)

    def get_model_tags(self, model_id):
        with self._lock:
            rows = self.conn.execute(
                """
                SELECT t.name
                FROM model_tags mt
                JOIN tags t ON t.tag_id=mt.tag_id
                WHERE mt.model_id=?
                ORDER BY mt.position
                """,
                (model_id,),
            ).fetchall()
        return [row[0] for row in rows]

    def update_main_tag(self, model_id, tag_name):
        normalized = normalize_tags([tag_name])
        if not model_id or not normalized:
            return False, "A tag name is required."
        name, key = normalized[0]
        try:
            with self._lock:
                cursor = self.conn.cursor()
                if not cursor.execute(
                    "SELECT 1 FROM models WHERE model_id=?", (model_id,)
                ).fetchone():
                    return False, "The model is not saved in the database."

                cursor.execute(
                    "INSERT OR IGNORE INTO tags (name, name_key) VALUES (?, ?)",
                    (name, key),
                )
                tag_id, name = cursor.execute(
                    "SELECT tag_id, name FROM tags WHERE name_key=?", (key,)
                ).fetchone()
                other_tag_ids = [
                    row[0] for row in cursor.execute(
                        """
                        SELECT tag_id FROM model_tags
                        WHERE model_id=? AND tag_id<>?
                        ORDER BY position
                        """,
                        (model_id, tag_id),
                    ).fetchall()
                ]
                cursor.execute("DELETE FROM model_tags WHERE model_id=?", (model_id,))
                for position, related_tag_id in enumerate([tag_id] + other_tag_ids):
                    cursor.execute(
                        """
                        INSERT INTO model_tags (model_id, tag_id, position)
                        VALUES (?, ?, ?)
                        """,
                        (model_id, related_tag_id, position),
                    )
                cursor.execute(
                    "UPDATE downloads SET main_tag=? WHERE model_id=?",
                    (name, model_id),
                )
                self.conn.commit()
            return True, None
        except Exception as e:
            self.conn.rollback()
            return False, str(e)

    def get_version_images(self, version_id):
        with self._lock:
            rows = self.conn.execute(
                """
                SELECT id, url, local_path, position
                FROM images
                WHERE version_id=?
                ORDER BY position, id
                """,
                (version_id,),
            ).fetchall()
        return [
            {
                "id": row[0],
                "url": row[1],
                "local_path": row[2],
                "position": row[3] if row[3] is not None else index,
            }
            for index, row in enumerate(rows)
        ]

    def update_version_image(self, image_id, version_id, local_path):
        with self._lock:
            cursor = self.conn.execute(
                """
                UPDATE images SET url=NULL, local_path=?
                WHERE id=? AND version_id=?
                """,
                (local_path, image_id, version_id),
            )
            if cursor.rowcount:
                self.conn.commit()
                return True
            self.conn.rollback()
            return False

    def delete_version_image(self, image_id, version_id):
        try:
            with self._lock:
                cursor = self.conn.cursor()
                row = cursor.execute(
                    "SELECT local_path FROM images WHERE id=? AND version_id=?",
                    (image_id, version_id),
                ).fetchone()
                if not row:
                    return False, None
                cursor.execute(
                    "DELETE FROM images WHERE id=? AND version_id=?",
                    (image_id, version_id),
                )
                remaining = cursor.execute(
                    """
                    SELECT id FROM images
                    WHERE version_id=?
                    ORDER BY position, id
                    """,
                    (version_id,),
                ).fetchall()
                for position, (remaining_id,) in enumerate(remaining):
                    cursor.execute(
                        "UPDATE images SET position=? WHERE id=?",
                        (position, remaining_id),
                    )
                self.conn.commit()
            return True, row[0]
        except Exception:
            self.conn.rollback()
            raise

    def is_image_path_referenced(self, local_path):
        if not local_path:
            return False
        with self._lock:
            return self.conn.execute(
                "SELECT 1 FROM images WHERE local_path=? LIMIT 1",
                (local_path,),
            ).fetchone() is not None

    def rename_downloaded_file(
        self, model_id, version_id, old_path, new_path, old_name, new_name
    ):
        try:
            with self._lock:
                cursor = self.conn.cursor()
                if old_path:
                    cursor.execute(
                        """
                        UPDATE files SET name=?, path=?
                        WHERE version_id=?
                          AND (path=? OR (path IS NULL AND name=?))
                        """,
                        (new_name, new_path, version_id, old_path, old_name),
                    )
                    cursor.execute(
                        """
                        UPDATE downloads SET file_path=?, original_file_name=?
                        WHERE model_id=? AND version_id=? AND file_path=?
                        """,
                        (new_path, new_name, model_id, version_id, old_path),
                    )
                else:
                    cursor.execute(
                        """
                        UPDATE files SET name=?, path=?
                        WHERE version_id=? AND path IS NULL AND name=?
                        """,
                        (new_name, new_path, version_id, old_name),
                    )
                    cursor.execute(
                        """
                        UPDATE downloads SET file_path=?, original_file_name=?
                        WHERE model_id=? AND version_id=? AND file_path IS NULL
                          AND original_file_name=?
                        """,
                        (new_path, new_name, model_id, version_id, old_name),
                    )
                if cursor.rowcount == 0:
                    self.conn.rollback()
                    return False
                self.conn.commit()
            return True
        except Exception:
            self.conn.rollback()
            raise

    def store_model(self, model_data, auto_commit=True):
        """Store model metadata in the database"""
        try:
            with self._lock:
                cursor = self.conn.cursor()
                if not upsert_model(cursor, model_data):
                    if auto_commit:
                        self.conn.rollback()
                    return False
                if auto_commit:
                    self.conn.commit()
                return True
        except Exception as e:
            if auto_commit:
                self.conn.rollback()
            print(f"Error storing model: {e}")
            return False

    def store_version(
        self,
        version_data,
        auto_commit=True,
        file_path=None,
        file_sha256=None,
        original_file_name=None,
    ):
        """Store version metadata in the database"""
        try:
            with self._lock:
                cursor = self.conn.cursor()
                if not upsert_version(cursor, version_data):
                    if auto_commit:
                        self.conn.rollback()
                    return False
                version_id = version_data.get('id')
                file_entries = version_data.get('files')
                path_matched = upsert_files(
                    cursor,
                    version_id,
                    file_entries,
                    path_hint=file_path,
                    path_sha256=file_sha256,
                    path_name=original_file_name or (os.path.basename(file_path) if file_path else None),
                )
                if file_path and not path_matched:
                    hashes = {'SHA256': file_sha256} if file_sha256 else {}
                    size_kb = (
                        os.path.getsize(file_path) / 1024
                        if os.path.isfile(file_path)
                        else None
                    )
                    upsert_files(
                        cursor,
                        version_id,
                        [{
                            'name': original_file_name or os.path.basename(file_path),
                            'type': 'Model',
                            'sizeKB': size_kb,
                            'format': os.path.splitext(file_path)[1].lstrip('.').lower() or None,
                            'hashes': hashes,
                            'primary': True,
                        }],
                        path_hint=file_path,
                        path_sha256=file_sha256,
                        path_name=original_file_name or os.path.basename(file_path),
                    )
                if auto_commit:
                    self.conn.commit()
                return True
        except Exception as e:
            if auto_commit:
                self.conn.rollback()
            print(f"Error storing version: {e}")
            return False

    def store_image(self, model_id, version_id, url, local_path, position=0, nsfw=False, width=None, height=None, is_gif=False, auto_commit=True):
        """Insert or update one image per model/version position."""
        try:
            with self._lock:
                cursor = self.conn.cursor()
                if not version_id:
                    table = "legacy_model_images"
                    owner_column = "model_id"
                    owner_id = model_id
                else:
                    table = "images"
                    owner_column = "version_id"
                    owner_id = version_id

                existing = cursor.execute(
                    f"""
                    SELECT id FROM {table}
                    WHERE {owner_column}=? AND position IS ?
                    ORDER BY id LIMIT 1
                    """,
                    (owner_id, position),
                ).fetchone()
                values = (
                    url,
                    local_path,
                    position,
                    int(is_gif),
                    width,
                    height,
                    int(nsfw),
                )
                if existing:
                    cursor.execute(
                        f"""
                        UPDATE {table}
                        SET url=?, local_path=?, position=?, is_gif=?,
                            width=?, height=?, nsfw_level=?
                        WHERE id=?
                        """,
                        values + (existing[0],),
                    )
                else:
                    count = cursor.execute(
                        f"SELECT COUNT(*) FROM {table} WHERE {owner_column}=?",
                        (owner_id,),
                    ).fetchone()[0]
                    if count >= MAX_IMAGES_PER_MODEL:
                        return False
                    cursor.execute(
                        f"""
                        INSERT INTO {table}
                            ({owner_column}, url, local_path, position, is_gif,
                             width, height, nsfw_level)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (owner_id,) + values,
                    )

                if auto_commit:
                    self.conn.commit()
                return True
        except Exception as e:
            print(f"Error storing image: {e}")
            return False

    def get_model_versions(self, model_id):
        """Return list of versions for a given model with essential metadata (offline reconstruction)."""
        out = []
        try:
            with self._lock:
                cur = self.conn.cursor()
                cur.execute('''
                    SELECT version_id, raw_json
                    FROM versions
                    WHERE model_id=?
                    ORDER BY published_at DESC, name ASC
                ''', (model_id,))
                rows = cur.fetchall()
                out = [
                    load_version_payload(cur, version_id, raw_json)
                    for version_id, raw_json in rows
                ]
        except Exception:
            pass
        return out
