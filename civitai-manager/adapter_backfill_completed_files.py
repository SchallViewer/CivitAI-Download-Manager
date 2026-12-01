import argparse
import os
import sqlite3
from pathlib import Path


def backfill_completed_files(database_path):
    connection = sqlite3.connect(database_path)
    inserted = 0
    skipped_orphan_versions = 0
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("BEGIN IMMEDIATE")
        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        if not {"downloads", "versions", "files"}.issubset(tables):
            raise RuntimeError("Database must have downloads, versions, and files tables")

        columns = {
            row[1] for row in connection.execute("PRAGMA table_info(files)")
        }
        required = {
            "version_id", "name", "type", "size_kb", "format", "download_url",
            "is_primary", "sha256", "path",
        }
        if not required.issubset(columns):
            raise RuntimeError("Database files table is not using the normalized schema")

        downloads = connection.execute(
            """
            SELECT version_id, original_file_name, file_path, file_size, file_sha256
            FROM downloads
            WHERE LOWER(TRIM(status))='completed'
            ORDER BY id
            """
        ).fetchall()
        for version_id, original_name, file_path, file_size_mb, file_sha256 in downloads:
            if not version_id or not connection.execute(
                "SELECT 1 FROM versions WHERE version_id=?", (version_id,)
            ).fetchone():
                skipped_orphan_versions += 1
                continue

            name = original_name or (os.path.basename(file_path) if file_path else None)
            existing = None
            if file_sha256:
                existing = connection.execute(
                    """
                    SELECT id FROM files
                    WHERE version_id=? AND UPPER(COALESCE(sha256,''))=UPPER(?)
                    LIMIT 1
                    """,
                    (version_id, file_sha256),
                ).fetchone()
            if existing is None and file_path:
                existing = connection.execute(
                    "SELECT id FROM files WHERE version_id=? AND path=? LIMIT 1",
                    (version_id, file_path),
                ).fetchone()
            if existing is None and name and not file_sha256 and not file_path:
                existing = connection.execute(
                    "SELECT id FROM files WHERE version_id=? AND name=? LIMIT 1",
                    (version_id, name),
                ).fetchone()
            if existing:
                continue

            connection.execute(
                """
                INSERT INTO files (
                    version_id, name, type, size_kb, format, download_url,
                    is_primary, sha256, path
                ) VALUES (?, ?, 'Model', ?, NULL, NULL, 1, ?, ?)
                """,
                (
                    version_id,
                    name,
                    float(file_size_mb) * 1024 if file_size_mb is not None else None,
                    file_sha256,
                    file_path,
                ),
            )
            inserted += 1

        connection.commit()
        return {
            "inserted": inserted,
            "skipped_orphan_versions": skipped_orphan_versions,
        }
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser(
        description="Create missing normalized file rows from Completed downloads."
    )
    parser.add_argument(
        "--db",
        default=str(Path(__file__).with_name("civitai_manager.db")),
        help="SQLite database path (defaults to civitai-manager/civitai_manager.db)",
    )
    args = parser.parse_args()
    database_path = os.path.abspath(args.db)
    print("Database: {}".format(database_path))
    result = backfill_completed_files(database_path)
    print(
        "Inserted {inserted} file rows; skipped {skipped_orphan_versions} "
        "completed downloads with no matching version.".format(**result)
    )


if __name__ == "__main__":
    main()
