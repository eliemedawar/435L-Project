"""Verify additive migration on a pre-index schema. Developed by: Marc Bteich."""
from sqlalchemy import text, inspect
from common.db import db
from database.migrate import PERFORMANCE_INDEXES, upgrade_performance_indexes


# Developed by: Marc Bteich
def test_existing_database_migration_is_idempotent(app):
    before = db.session.execute(text('SELECT id, asset_name FROM assets ORDER BY id')).all()
    db.session.remove()
    with db.engine.begin() as connection:
        for table, name, columns in PERFORMANCE_INDEXES:
            connection.execute(text(f'DROP INDEX IF EXISTS {name}'))
    upgrade_performance_indexes()
    upgrade_performance_indexes()
    after = db.session.execute(text('SELECT id, asset_name FROM assets ORDER BY id')).all()
    assert after == before
    for table, name, columns in PERFORMANCE_INDEXES:
        assert name in {i['name'] for i in inspect(db.engine).get_indexes(table)}
    plans = db.session.execute(text("EXPLAIN QUERY PLAN SELECT * FROM vulnerabilities WHERE cve_id='CVE-2026-1234'")).all()
    assert 'ix_vulnerabilities_cve_id' in str(plans)
