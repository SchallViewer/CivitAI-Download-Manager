import argparse
import os
import sqlite3
import sys
from pathlib import Path

from image_storage import IMAGES_ROOT


TABLE_OWNERS = {
    "images": "version_id",
    "legacy_model_images": "model_id",
}
APP_DIR = Path(__file__).resolve().parent
DEFAULT_DATABASE = APP_DIR / "civitai_manager.db"


def _resolve_image_path(local_path):
    if not local_path:
        return None
    path = os.path.expanduser(str(local_path))
    if os.path.isabs(path):
        return os.path.abspath(path)
    for base in (str(APP_DIR), os.getcwd()):
        candidate = os.path.abspath(os.path.join(base, path))
        if os.path.isfile(candidate):
            return candidate
    return os.path.abspath(os.path.join(str(APP_DIR), path))


def _is_under_directory(path, directory):
    if not path:
        return False
    try:
        return os.path.commonpath(
            [os.path.normcase(path), os.path.normcase(directory)]
        ) == os.path.normcase(directory)
    except ValueError:
        return False


def _survivor_rank(row, canonical_images_dir):
    row_id, _owner_id, _position, local_path = row
    resolved_path = _resolve_image_path(local_path)
    exists = bool(resolved_path and os.path.isfile(resolved_path))
    if exists and _is_under_directory(resolved_path, canonical_images_dir):
        priority = 0
    elif exists:
        priority = 1
    else:
        priority = 2
    return priority, int(row_id)


def plan_duplicate_deletions(
    connection,
    tables=tuple(TABLE_OWNERS),
    canonical_images_dir=IMAGES_ROOT,
):
    canonical_images_dir = os.path.normcase(os.path.abspath(canonical_images_dir))
    plans = []
    for table in tables:
        owner_column = TABLE_OWNERS.get(table)
        if owner_column is None:
            raise ValueError(f"Unsupported image table: {table}")
        exists = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (table,),
        ).fetchone()
        if not exists:
            raise RuntimeError(f"Required image table is missing: {table}")

        rows = connection.execute(
            f"""
            SELECT id, {owner_column}, position, local_path
            FROM {table}
            ORDER BY {owner_column}, position, id
            """
        ).fetchall()
        grouped = {}
        for row in rows:
            if row[1] is None:
                continue
            grouped.setdefault((row[1], row[2]), []).append(row)

        for (owner_id, position), group in grouped.items():
            if len(group) < 2:
                continue
            ordered = sorted(
                group,
                key=lambda row: _survivor_rank(row, canonical_images_dir),
            )
            keeper = ordered[0]
            plans.append({
                "table": table,
                "owner_column": owner_column,
                "owner_id": owner_id,
                "position": position,
                "keep_id": keeper[0],
                "keep_path": keeper[3],
                "delete_ids": [row[0] for row in ordered[1:]],
                "delete_paths": [row[3] for row in ordered[1:]],
            })
    return plans


def apply_duplicate_deletions(connection, plans):
    deleted_count = 0
    for plan in plans:
        ids = plan["delete_ids"]
        placeholders = ",".join("?" for _ in ids)
        cursor = connection.execute(
            f"DELETE FROM {plan['table']} WHERE id IN ({placeholders})",
            ids,
        )
        if cursor.rowcount != len(ids):
            raise RuntimeError(
                f"Expected to delete {len(ids)} rows from {plan['table']}, "
                f"deleted {cursor.rowcount}"
            )
        deleted_count += cursor.rowcount
    return deleted_count


def _print_plan(plans):
    deleted_count = 0
    for plan in plans:
        deleted_ids = ", ".join(str(row_id) for row_id in plan["delete_ids"])
        print(
            f"{plan['table']} {plan['owner_column']}={plan['owner_id']} "
            f"position={plan['position']}: keep id={plan['keep_id']} "
            f"({plan['keep_path']}); delete ids={deleted_ids}"
        )
        deleted_count += len(plan["delete_ids"])
    return deleted_count


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(errors="backslashreplace")

    parser = argparse.ArgumentParser(
        description=(
            "Find repeated image positions. Dry-run by default; pass --apply "
            "to delete duplicate database rows. Image files are never deleted."
        )
    )
    parser.add_argument(
        "--database",
        type=Path,
        default=DEFAULT_DATABASE,
        help=f"SQLite database path (default: {DEFAULT_DATABASE})",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Delete planned duplicate rows; close the app before using this option.",
    )
    args = parser.parse_args(argv)
    database_path = args.database.expanduser().resolve()
    if not database_path.is_file():
        print(f"Database not found: {database_path}", file=sys.stderr)
        return 2

    connection = None
    try:
        connection = sqlite3.connect(str(database_path), timeout=10)
        connection.execute("PRAGMA busy_timeout=10000")
        if args.apply:
            connection.execute("BEGIN IMMEDIATE")
        plans = plan_duplicate_deletions(connection)
        planned_count = _print_plan(plans)
        if not plans:
            print("No duplicate image positions found.")
        elif args.apply:
            deleted_count = apply_duplicate_deletions(connection, plans)
            connection.commit()
            print(f"Deleted {deleted_count} duplicate database row(s). Image files were left untouched.")
        else:
            print(
                f"Dry run: {planned_count} row(s) would be deleted. "
                "Re-run with --apply to apply these changes."
            )
        return 0
    except Exception as error:
        if connection is not None:
            connection.rollback()
        print(f"Image cleanup failed: {error}", file=sys.stderr)
        return 1
    finally:
        if connection is not None:
            connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
