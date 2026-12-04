"""Query-plan driven indexes for the notifications table (Sprint II optimization). Developed by: Zoulfikar Shokor.

EXPLAIN QUERY PLAN on the Sprint I schema showed:
  inbox   WHERE user_id=? ORDER BY created_at DESC, id DESC  -> index on user_id, then USE TEMP B-TREE FOR ORDER BY
  search  WHERE severity=? ORDER BY created_at DESC, id DESC -> SCAN notifications + USE TEMP B-TREE FOR ORDER BY

A composite index whose columns follow the filter and then the sort order lets SQLite read the rows
already sorted, so the extra sort (and, for severity, the full table scan) disappears.

The indexes are added in place with CREATE INDEX IF NOT EXISTS: no table is recreated, no row changes,
safe to run on every start and on databases created before Sprint II.
"""
from sqlalchemy import inspect, text

from common.db import db

INDEXES = (
    ("ix_notifications_user_created", "user_id, created_at, id"),
    ("ix_notifications_severity_created", "severity, created_at, id"),
)


# Developed by: Zoulfikar Shokor
def ensure_indexes():
    """Create the notification indexes if the table exists and they are missing. Returns the names created."""
    if "notifications" not in inspect(db.engine).get_table_names():
        return []
    existing = {index["name"] for index in inspect(db.engine).get_indexes("notifications")}
    created = []
    with db.engine.begin() as connection:
        for name, columns in INDEXES:
            if name not in existing:
                connection.execute(text(f"CREATE INDEX IF NOT EXISTS {name} ON notifications ({columns})"))
                created.append(name)
    return created
