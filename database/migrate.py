"""Non-destructive upgrade for Marc's action-history column. Developed by: Marc Bteich."""
from common.db import db
from sqlalchemy import inspect, text

PERFORMANCE_INDEXES = (
    ('assets', 'ix_assets_ip_address', 'ip_address'),
    ('assets', 'ix_assets_type_criticality', 'asset_type, criticality'),
    ('threats', 'ix_threats_severity_type', 'severity, threat_type'),
    ('threats', 'ix_threats_recent', 'date_added, id'),
    ('vulnerabilities', 'ix_vulnerabilities_cve_id', 'cve_id'),
    ('vulnerabilities', 'ix_vulnerabilities_severity_status', 'severity, status'),
)


def upgrade_action_history():
    """Run in an app context before using a pre-Playbooks development database."""
    inspector = inspect(db.engine)
    if 'response_actions' in inspector.get_table_names():
        columns = {c['name'] for c in inspector.get_columns('response_actions')}
        if 'execution_history' not in columns:
            with db.engine.begin() as connection:
                connection.execute(text("ALTER TABLE response_actions ADD COLUMN execution_history JSON NOT NULL DEFAULT '[]'"))


# Developed by: Marc Bteich
def upgrade_performance_indexes():
    """Add indexes in place, with no table recreation or row changes; safe to repeat."""
    existing = set(inspect(db.engine).get_table_names())
    with db.engine.begin() as connection:
        for table, name, columns in PERFORMANCE_INDEXES:
            if table in existing:
                connection.execute(text(f'CREATE INDEX IF NOT EXISTS {name} ON {table} ({columns})'))


# Developed by: Marc Bteich
def main():
    import argparse
    from flask import Flask
    parser = argparse.ArgumentParser(description='Non-destructive Marc migrations; explicit database required')
    parser.add_argument('--database-url', required=True)
    args = parser.parse_args()
    app = Flask('marc_migrate')
    app.config['SQLALCHEMY_DATABASE_URI'] = args.database_url
    db.init_app(app)
    with app.app_context():
        upgrade_action_history()
        upgrade_performance_indexes()
        print('Additive action-history and performance-index migrations completed')
        db.session.remove()
        db.engine.dispose()


if __name__ == '__main__':
    main()
