import json
import os
import unicodedata
from diagnostics_options import is_debug_enabled


def normalize_key(value):
    if value is None:
        return None
    value = unicodedata.normalize("NFC", str(value).strip())
    return value.casefold() if value else None


def normalize_tags(value):
    if not isinstance(value, list):
        return []
    result = []
    seen = set()
    for item in value:
        name = item.get("name") if isinstance(item, dict) else item
        if not isinstance(name, str):
            continue
        name = name.strip()
        key = normalize_key(name)
        if not name or not key or key in seen:
            continue
        seen.add(key)
        result.append((name, key))
    return result


def normalize_creator(value):
    if isinstance(value, dict):
        username = value.get("username")
        image_url = value.get("image") or value.get("imageUrl")
    else:
        username = value
        image_url = None
    if not isinstance(username, str) or not username.strip():
        return None, None
    return username.strip(), image_url.strip() if isinstance(image_url, str) and image_url.strip() else None


def merge_raw_json(existing, incoming):
    existing_obj = existing if isinstance(existing, dict) else {}
    incoming_obj = incoming if isinstance(incoming, dict) else {}
    merged = dict(existing_obj)
    for key, value in incoming_obj.items():
        if isinstance(value, list):
            merged[key] = list(value)
        elif value is not None:
            merged[key] = value
    return merged


def parse_json_object(value):
    if isinstance(value, dict):
        return dict(value)
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except (TypeError, ValueError):
            return {}
    return {}


def _log_payload_sources(
    kind, record_id, normalized_fields, name_source=None,
    has_normalized_row=True,
):
    details = f"[DEBUG][DB LOAD] {kind} id={record_id}"
    if name_source:
        details += f" name_source={name_source}"
    details += f" normalized_fields={','.join(sorted(normalized_fields)) or 'none'}"
    if not has_normalized_row:
        details += " [LAST RESORT] raw_json_payload=no_normalized_row"
    elif name_source == "raw_json":
        details += " [LAST RESORT] name=raw_json"
    if is_debug_enabled("model_loading"):
        print(details)


def load_model_payload(cursor, model_id, raw_json, download_name=None):
    payload = parse_json_object(raw_json)
    normalized_fields = set()
    row = cursor.execute(
        """
        SELECT m.creator_id, m.name, m.type, m.base_model, m.url, m.description,
               m.published_at, m.updated_at, m.nsfw_level, m.availability,
               m.allow_no_credit, m.allow_derivatives, m.allow_different_license,
               m.download_count, m.thumbs_up_count, c.username, c.image_url
        FROM models m
        LEFT JOIN creators c ON c.creator_id=m.creator_id
        WHERE m.model_id=?
        """,
        (model_id,),
    ).fetchone()
    if not row:
        payload["id"] = model_id
        normalized_fields.add("id")
        if download_name:
            payload["name"] = download_name
            normalized_fields.add("name")
            name_source = "downloads.model_name"
        elif "name" in payload:
            name_source = "raw_json"
        else:
            name_source = "missing"
        _log_payload_sources(
            "model", model_id, normalized_fields,
            name_source, has_normalized_row=False,
        )
        return payload

    (
        creator_id, name, model_type, base_model, url, description,
        published_at, updated_at, nsfw_level, availability,
        allow_no_credit, allow_derivatives, allow_different_license,
        download_count, thumbs_up_count, creator_username, creator_image,
    ) = row
    fields = {
        "type": model_type,
        "baseModel": base_model,
        "url": url,
        "description": description,
        "publishedAt": published_at,
        "updatedAt": updated_at,
        "nsfwLevel": nsfw_level,
        "availability": availability,
        "allowNoCredit": allow_no_credit,
        "allowDerivatives": allow_derivatives,
        "allowDifferentLicense": allow_different_license,
        "downloadCount": download_count,
        "thumbsUpCount": thumbs_up_count,
    }
    payload.update({key: value for key, value in fields.items() if value is not None})
    normalized_fields.update(
        key for key, value in fields.items() if value is not None
    )
    payload["id"] = model_id
    normalized_fields.add("id")
    if name is not None:
        payload["name"] = name
        normalized_fields.add("name")
        name_source = "models.name"
    elif download_name:
        payload["name"] = download_name
        normalized_fields.add("name")
        name_source = "downloads.model_name"
    elif "name" in payload:
        name_source = "raw_json"
    else:
        name_source = "missing"

    if creator_id is not None and creator_username:
        creator = payload.get("creator")
        creator = dict(creator) if isinstance(creator, dict) else {}
        creator["username"] = creator_username
        if creator_image is not None:
            creator["image"] = creator_image
        payload["creator"] = creator
        normalized_fields.add("creator")

    tags = [
        row[0] for row in cursor.execute(
            """
            SELECT t.name FROM model_tags mt
            JOIN tags t ON t.tag_id=mt.tag_id
            WHERE mt.model_id=? ORDER BY mt.position
            """,
            (model_id,),
        ).fetchall()
    ]
    payload["tags"] = tags
    normalized_fields.add("tags")

    commercial_uses = [
        row[0] for row in cursor.execute(
            "SELECT use_name FROM model_commercial_uses WHERE model_id=? ORDER BY position",
            (model_id,),
        ).fetchall()
    ]
    payload["allowCommercialUse"] = commercial_uses
    normalized_fields.add("allowCommercialUse")

    stats = payload.get("stats")
    stats = dict(stats) if isinstance(stats, dict) else {}
    if download_count is not None:
        stats["downloadCount"] = download_count
    if thumbs_up_count is not None:
        stats["thumbsUpCount"] = thumbs_up_count
    if download_count is not None or thumbs_up_count is not None:
        normalized_fields.add("stats")
    if stats:
        payload["stats"] = stats

    versions = cursor.execute(
        """
        SELECT version_id, raw_json FROM versions
        WHERE model_id=?
        ORDER BY published_at DESC, name ASC
        """,
        (model_id,),
    ).fetchall()
    if versions:
        payload["modelVersions"] = [
            load_version_payload(cursor, version_id, version_json)
            for version_id, version_json in versions
        ]
        normalized_fields.add("modelVersions")
    _log_payload_sources(
        "model", model_id, normalized_fields, name_source,
    )
    return payload


def load_version_payload(cursor, version_id, raw_json):
    payload = parse_json_object(raw_json)
    normalized_fields = set()
    row = cursor.execute(
        """
        SELECT model_id, name, base_model, base_model_type, status, availability,
               published_at, updated_at, nsfw_level, description, download_count,
               thumbs_up_count
        FROM versions WHERE version_id=?
        """,
        (version_id,),
    ).fetchone()
    if not row:
        payload["id"] = version_id
        normalized_fields.add("id")
        _log_payload_sources(
            "version", version_id, normalized_fields,
            has_normalized_row=False,
        )
        return payload

    (
        model_id, name, base_model, base_model_type, status, availability,
        published_at, updated_at, nsfw_level, description, download_count,
        thumbs_up_count,
    ) = row
    fields = {
        "modelId": model_id,
        "name": name,
        "baseModel": base_model,
        "baseModelType": base_model_type,
        "status": status,
        "availability": availability,
        "publishedAt": published_at,
        "updatedAt": updated_at,
        "nsfwLevel": nsfw_level,
        "description": description,
        "downloadCount": download_count,
        "thumbsUpCount": thumbs_up_count,
    }
    payload.update({key: value for key, value in fields.items() if value is not None})
    normalized_fields.update(
        key for key, value in fields.items() if value is not None
    )
    payload["id"] = version_id
    normalized_fields.add("id")

    words = [
        row[0] for row in cursor.execute(
            "SELECT word FROM version_trained_words WHERE version_id=? ORDER BY position",
            (version_id,),
        ).fetchall()
    ]
    payload["trainedWords"] = words
    normalized_fields.add("trainedWords")

    file_rows = cursor.execute(
        """
        SELECT api_file_id, name, type, size_kb, format, download_url,
               is_primary, sha256, path, pickle_scan, virus_scan, scanned_at
        FROM files WHERE version_id=?
        ORDER BY is_primary DESC, id
        """,
        (version_id,),
    ).fetchall()
    if file_rows:
        raw_files = payload.get("files")
        raw_files = raw_files if isinstance(raw_files, list) else []
        files = []
        for file_row in file_rows:
            (
                api_file_id, file_name, file_type, size_kb, file_format,
                download_url, is_primary, sha256, path, pickle_scan,
                virus_scan, scanned_at,
            ) = file_row
            match = next(
                (
                    item for item in raw_files
                    if isinstance(item, dict) and (
                        (api_file_id is not None and item.get("id") == api_file_id)
                        or (file_name and item.get("name") == file_name)
                    )
                ),
                {},
            )
            file_payload = dict(match)
            file_fields = {
                "id": api_file_id,
                "name": file_name,
                "type": file_type,
                "sizeKB": size_kb,
                "format": file_format,
                "downloadUrl": download_url,
                "primary": bool(is_primary) if is_primary is not None else None,
                "localPath": path,
                "pickleScan": pickle_scan,
                "virusScan": virus_scan,
                "scannedAt": scanned_at,
            }
            file_payload.update({
                key: value for key, value in file_fields.items()
                if value is not None
            })
            hashes = file_payload.get("hashes")
            if sha256:
                hashes = dict(hashes) if isinstance(hashes, dict) else {}
                hashes["SHA256"] = sha256
                file_payload["hashes"] = hashes
            files.append(file_payload)
        payload["files"] = files
        normalized_fields.add("files")

    image_rows = cursor.execute(
        """
        SELECT url, local_path, position, is_gif, media_type, width, height,
               nsfw_level, blurhash
        FROM images WHERE version_id=?
        ORDER BY position, id
        """,
        (version_id,),
    ).fetchall()
    if image_rows:
        raw_images = payload.get("images")
        raw_images = raw_images if isinstance(raw_images, list) else []
        images = []
        for (
            url, local_path, position, is_gif, media_type, width, height,
            nsfw_level, blurhash,
        ) in image_rows:
            match = raw_images[position] if (
                isinstance(position, int) and 0 <= position < len(raw_images)
                and isinstance(raw_images[position], dict)
            ) else {}
            image_payload = dict(match)
            image_fields = {
                "url": url,
                "localPath": local_path,
                "position": position,
                "isGif": bool(is_gif) if is_gif is not None else None,
                "type": media_type,
                "width": width,
                "height": height,
                "nsfwLevel": nsfw_level,
                "blurhash": blurhash,
            }
            image_payload.update({
                key: value for key, value in image_fields.items()
                if value is not None
            })
            images.append(image_payload)
        payload["images"] = images
        normalized_fields.add("images")
    _log_payload_sources(
        "version", version_id, normalized_fields,
    )
    return payload


def select_main_tag(tags, priority=None):
    normalized = normalize_tags(tags)
    if not normalized:
        return "Other"
    priority_names = []
    if isinstance(priority, str):
        priority_names = [p.strip() for p in priority.split(",") if p.strip()]
    elif isinstance(priority, (list, tuple)):
        priority_names = [str(p).strip() for p in priority if str(p).strip()]
    by_key = {key: name for name, key in normalized}
    for priority_name in priority_names:
        key = normalize_key(priority_name)
        if key in by_key:
            return by_key[key]
    return normalized[0][0]


def upsert_creator(cursor, creator_value):
    username, image_url = normalize_creator(creator_value)
    if username is None:
        return None
    key = normalize_key(username)
    cursor.execute("SELECT creator_id, image_url FROM creators WHERE username_key=?", (key,))
    row = cursor.fetchone()
    if row:
        creator_id, existing_url = row
        if image_url:
            cursor.execute("UPDATE creators SET image_url=? WHERE creator_id=?", (image_url, creator_id))
        return creator_id
    cursor.execute(
        "INSERT INTO creators (username, username_key, image_url) VALUES (?, ?, ?)",
        (username, key, image_url),
    )
    return cursor.lastrowid


def upsert_model(cursor, model_data, existing_raw=None):
    model_id = model_data.get("id")
    if not model_id:
        return False
    existing = parse_json_object(existing_raw)
    raw = merge_raw_json(existing, model_data)
    creator_id = upsert_creator(cursor, model_data.get("creator"))

    cursor.execute("PRAGMA table_info(models)")
    model_columns = {row[1] for row in cursor.fetchall()}
    if "raw_json" in model_columns:
        cursor.execute("SELECT raw_json FROM models WHERE model_id=?", (model_id,))
    elif "metadata" in model_columns:
        cursor.execute("SELECT metadata FROM models WHERE model_id=?", (model_id,))
    else:
        cursor.execute("SELECT NULL")
    row = cursor.fetchone()
    if row:
        raw = merge_raw_json(parse_json_object(row[0]), model_data)

    cursor.execute(
        """
        INSERT INTO models (
            model_id, creator_id, name, type, base_model, url, description,
            published_at, updated_at, nsfw_level, availability,
            allow_no_credit, allow_derivatives, allow_different_license,
            download_count, thumbs_up_count, raw_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(model_id) DO UPDATE SET
            creator_id=CASE
                WHEN excluded.creator_id IS NULL THEN models.creator_id
                ELSE excluded.creator_id
            END,
            name=CASE WHEN excluded.name IS NULL THEN models.name ELSE excluded.name END,
            type=CASE WHEN excluded.type IS NULL THEN models.type ELSE excluded.type END,
            base_model=CASE WHEN excluded.base_model IS NULL THEN models.base_model ELSE excluded.base_model END,
            url=CASE WHEN excluded.url IS NULL THEN models.url ELSE excluded.url END,
            description=CASE WHEN excluded.description IS NULL THEN models.description ELSE excluded.description END,
            published_at=CASE WHEN excluded.published_at IS NULL THEN models.published_at ELSE excluded.published_at END,
            updated_at=CASE WHEN excluded.updated_at IS NULL THEN models.updated_at ELSE excluded.updated_at END,
            nsfw_level=CASE WHEN excluded.nsfw_level IS NULL THEN models.nsfw_level ELSE excluded.nsfw_level END,
            availability=CASE WHEN excluded.availability IS NULL THEN models.availability ELSE excluded.availability END,
            allow_no_credit=CASE WHEN excluded.allow_no_credit IS NULL THEN models.allow_no_credit ELSE excluded.allow_no_credit END,
            allow_derivatives=CASE WHEN excluded.allow_derivatives IS NULL THEN models.allow_derivatives ELSE excluded.allow_derivatives END,
            allow_different_license=CASE WHEN excluded.allow_different_license IS NULL THEN models.allow_different_license ELSE excluded.allow_different_license END,
            download_count=CASE WHEN excluded.download_count IS NULL THEN models.download_count ELSE excluded.download_count END,
            thumbs_up_count=CASE WHEN excluded.thumbs_up_count IS NULL THEN models.thumbs_up_count ELSE excluded.thumbs_up_count END,
            raw_json=excluded.raw_json
        """,
        (
            model_id,
            creator_id,
            model_data.get("name"),
            model_data.get("type"),
            model_data.get("baseModel") or model_data.get("base_model"),
            model_data.get("url") or f"https://civitai.com/models/{model_id}",
            model_data.get("description"),
            model_data.get("publishedAt") or model_data.get("createdAt") or model_data.get("published_at"),
            model_data.get("updatedAt") or model_data.get("updated_at"),
            model_data.get("nsfwLevel") if "nsfwLevel" in model_data else model_data.get("nsfw_level"),
            model_data.get("availability"),
            model_data.get("allowNoCredit") if "allowNoCredit" in model_data else model_data.get("allow_no_credit"),
            model_data.get("allowDerivatives") if "allowDerivatives" in model_data else model_data.get("allow_derivatives"),
            model_data.get("allowDifferentLicense") if "allowDifferentLicense" in model_data else model_data.get("allow_different_license"),
            model_data.get("downloadCount") if "downloadCount" in model_data else model_data.get("download_count"),
            model_data.get("thumbsUpCount") if "thumbsUpCount" in model_data else model_data.get("thumbs_up_count"),
            json.dumps(raw, ensure_ascii=False),
        ),
    )
    if "creator" in model_data:
        if creator_id is None:
            cursor.execute("UPDATE models SET creator_id=NULL WHERE model_id=?", (model_id,))

    if "tags" in model_data:
        cursor.execute("DELETE FROM model_tags WHERE model_id=?", (model_id,))
        for position, (name, key) in enumerate(normalize_tags(model_data.get("tags"))):
            cursor.execute("INSERT OR IGNORE INTO tags (name, name_key) VALUES (?, ?)", (name, key))
            cursor.execute("SELECT tag_id FROM tags WHERE name_key=?", (key,))
            tag_id = cursor.fetchone()[0]
            cursor.execute(
                "INSERT INTO model_tags (model_id, tag_id, position) VALUES (?, ?, ?)",
                (model_id, tag_id, position),
            )

    if "allowCommercialUse" in model_data:
        cursor.execute("DELETE FROM model_commercial_uses WHERE model_id=?", (model_id,))
        uses = model_data.get("allowCommercialUse")
        if isinstance(uses, list):
            for position, use in enumerate(uses):
                if isinstance(use, str) and use.strip():
                    cursor.execute(
                        "INSERT INTO model_commercial_uses (model_id, position, use_name) VALUES (?, ?, ?)",
                        (model_id, position, use.strip()),
                    )
    return True


def upsert_version(cursor, version_data):
    version_id = version_data.get("id")
    model_id = version_data.get("modelId") or version_data.get("model_id") or (version_data.get("model") or {}).get("id")
    if not version_id or not model_id:
        return False
    cursor.execute("PRAGMA table_info(versions)")
    version_columns = {row[1] for row in cursor.fetchall()}
    if "raw_json" in version_columns:
        cursor.execute("SELECT raw_json FROM versions WHERE version_id=?", (version_id,))
    elif "metadata" in version_columns:
        cursor.execute("SELECT metadata FROM versions WHERE version_id=?", (version_id,))
    else:
        cursor.execute("SELECT NULL")
    row = cursor.fetchone()
    existing = parse_json_object(row[0]) if row else {}
    raw = merge_raw_json(existing, version_data)
    cursor.execute(
        """
        INSERT INTO versions (
            version_id, model_id, name, base_model, base_model_type, status,
            availability, published_at, updated_at, nsfw_level, description,
            download_count, thumbs_up_count, raw_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(version_id) DO UPDATE SET
            model_id=CASE WHEN excluded.model_id IS NULL THEN versions.model_id ELSE excluded.model_id END,
            name=CASE WHEN excluded.name IS NULL THEN versions.name ELSE excluded.name END,
            base_model=CASE WHEN excluded.base_model IS NULL THEN versions.base_model ELSE excluded.base_model END,
            base_model_type=CASE WHEN excluded.base_model_type IS NULL THEN versions.base_model_type ELSE excluded.base_model_type END,
            status=CASE WHEN excluded.status IS NULL THEN versions.status ELSE excluded.status END,
            availability=CASE WHEN excluded.availability IS NULL THEN versions.availability ELSE excluded.availability END,
            published_at=CASE WHEN excluded.published_at IS NULL THEN versions.published_at ELSE excluded.published_at END,
            updated_at=CASE WHEN excluded.updated_at IS NULL THEN versions.updated_at ELSE excluded.updated_at END,
            nsfw_level=CASE WHEN excluded.nsfw_level IS NULL THEN versions.nsfw_level ELSE excluded.nsfw_level END,
            description=CASE WHEN excluded.description IS NULL THEN versions.description ELSE excluded.description END,
            download_count=CASE WHEN excluded.download_count IS NULL THEN versions.download_count ELSE excluded.download_count END,
            thumbs_up_count=CASE WHEN excluded.thumbs_up_count IS NULL THEN versions.thumbs_up_count ELSE excluded.thumbs_up_count END,
            raw_json=excluded.raw_json
        """,
        (
            version_id,
            model_id,
            version_data.get("name"),
            version_data.get("baseModel") or version_data.get("base_model"),
            version_data.get("baseModelType") or version_data.get("base_model_type"),
            version_data.get("status"),
            version_data.get("availability"),
            version_data.get("publishedAt") or version_data.get("createdAt") or version_data.get("published_at"),
            version_data.get("updatedAt") or version_data.get("updated_at"),
            version_data.get("nsfwLevel") if "nsfwLevel" in version_data else version_data.get("nsfw_level"),
            version_data.get("description"),
            version_data.get("downloadCount") if "downloadCount" in version_data else version_data.get("download_count"),
            version_data.get("thumbsUpCount") if "thumbsUpCount" in version_data else version_data.get("thumbs_up_count"),
            json.dumps(raw, ensure_ascii=False),
        ),
    )
    if "trainedWords" in version_data:
        cursor.execute("DELETE FROM version_trained_words WHERE version_id=?", (version_id,))
        words = version_data.get("trainedWords")
        if isinstance(words, list):
            for position, word in enumerate(words):
                if isinstance(word, str):
                    cursor.execute(
                        "INSERT INTO version_trained_words (version_id, position, word) VALUES (?, ?, ?)",
                        (version_id, position, word),
                    )
    return True


def upsert_files(
    cursor,
    version_id,
    file_entries,
    path_hint=None,
    path_sha256=None,
    path_name=None,
    path_api_file_id=None,
):
    if not isinstance(file_entries, list):
        return False
    valid_entries = [entry for entry in file_entries if isinstance(entry, dict)]
    path_matched = False
    for file_entry in valid_entries:
        api_file_id = file_entry.get("id")
        hashes = file_entry.get("hashes") if isinstance(file_entry.get("hashes"), dict) else {}
        sha256 = hashes.get("SHA256") or file_entry.get("sha256")
        entry_name = file_entry.get("name")
        names_match = bool(
            path_name and entry_name
            and os.path.basename(str(path_name).replace("\\", "/")).casefold()
            == os.path.basename(str(entry_name).replace("\\", "/")).casefold()
        )
        hashes_match = bool(
            path_sha256 and sha256
            and str(path_sha256).casefold() == str(sha256).casefold()
        )
        entry_path = None
        if path_api_file_id is not None:
            matches_download = api_file_id == path_api_file_id
        elif path_sha256 and sha256:
            matches_download = hashes_match
        else:
            matches_download = names_match or (len(valid_entries) == 1 and not path_sha256 and not path_name)
        if path_hint and matches_download:
            entry_path = path_hint
            path_matched = True
        size_kb = file_entry.get("sizeKB")
        if size_kb is None:
            size_kb = file_entry.get("size_kb")
        existing_file_id = None
        if api_file_id is not None:
            row = cursor.execute(
                "SELECT id FROM files WHERE api_file_id=?",
                (api_file_id,),
            ).fetchone()
            existing_file_id = row[0] if row else None
        if existing_file_id is None and sha256:
            row = cursor.execute(
                """SELECT id FROM files WHERE version_id=? AND UPPER(sha256)=UPPER(?)
                   AND (? IS NULL OR api_file_id IS NULL)""",
                (version_id, sha256, api_file_id),
            ).fetchone()
            existing_file_id = row[0] if row else None
        if existing_file_id is None and file_entry.get("name"):
            row = cursor.execute(
                """SELECT id FROM files WHERE version_id=? AND name=?
                   AND (? IS NULL OR api_file_id IS NULL)""",
                (version_id, entry_name, api_file_id),
            ).fetchone()
            existing_file_id = row[0] if row else None
        if existing_file_id is not None:
            cursor.execute(
                """
                UPDATE files SET
                    api_file_id=COALESCE(?, api_file_id),
                    version_id=?,
                    name=COALESCE(?, name),
                    type=COALESCE(?, type),
                    size_kb=COALESCE(?, size_kb),
                    format=COALESCE(?, format),
                    download_url=COALESCE(?, download_url),
                    is_primary=COALESCE(?, is_primary),
                    sha256=COALESCE(?, sha256),
                    path=COALESCE(?, path),
                    pickle_scan=COALESCE(?, pickle_scan),
                    virus_scan=COALESCE(?, virus_scan),
                    scanned_at=COALESCE(?, scanned_at)
                WHERE id=?
                """,
                (
                    api_file_id,
                    version_id,
                    file_entry.get("name"),
                    file_entry.get("type"),
                    size_kb,
                    file_entry.get("format"),
                    file_entry.get("downloadUrl") or file_entry.get("download_url"),
                    1 if file_entry.get("primary") or file_entry.get("isPrimary") or file_entry.get("is_primary") else None,
                    sha256,
                    entry_path,
                    file_entry.get("pickleScan") or file_entry.get("pickle_scan"),
                    file_entry.get("virusScan") or file_entry.get("virus_scan"),
                    file_entry.get("scannedAt") or file_entry.get("scanned_at"),
                    existing_file_id,
                ),
            )
            continue
        cursor.execute(
            """
            INSERT INTO files (
                api_file_id, version_id, name, type, size_kb, format,
                download_url, is_primary, sha256, path,
                pickle_scan, virus_scan, scanned_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(api_file_id) DO UPDATE SET
                version_id=excluded.version_id,
                name=CASE WHEN excluded.name IS NULL THEN files.name ELSE excluded.name END,
                type=CASE WHEN excluded.type IS NULL THEN files.type ELSE excluded.type END,
                size_kb=CASE WHEN excluded.size_kb IS NULL THEN files.size_kb ELSE excluded.size_kb END,
                format=CASE WHEN excluded.format IS NULL THEN files.format ELSE excluded.format END,
                download_url=CASE WHEN excluded.download_url IS NULL THEN files.download_url ELSE excluded.download_url END,
                is_primary=CASE WHEN excluded.is_primary IS NULL THEN files.is_primary ELSE excluded.is_primary END,
                sha256=CASE WHEN excluded.sha256 IS NULL THEN files.sha256 ELSE excluded.sha256 END,
                path=CASE WHEN excluded.path IS NULL THEN files.path ELSE excluded.path END,
                pickle_scan=CASE WHEN excluded.pickle_scan IS NULL THEN files.pickle_scan ELSE excluded.pickle_scan END,
                virus_scan=CASE WHEN excluded.virus_scan IS NULL THEN files.virus_scan ELSE excluded.virus_scan END,
                scanned_at=CASE WHEN excluded.scanned_at IS NULL THEN files.scanned_at ELSE excluded.scanned_at END
            """,
            (
                api_file_id,
                version_id,
                file_entry.get("name"),
                file_entry.get("type"),
                size_kb,
                file_entry.get("format"),
                file_entry.get("downloadUrl") or file_entry.get("download_url"),
                1 if file_entry.get("primary") or file_entry.get("isPrimary") or file_entry.get("is_primary") else 0,
                sha256,
                entry_path,
                file_entry.get("pickleScan") or file_entry.get("pickle_scan"),
                file_entry.get("virusScan") or file_entry.get("virus_scan"),
                file_entry.get("scannedAt") or file_entry.get("scanned_at"),
            ),
        )
    return path_matched
