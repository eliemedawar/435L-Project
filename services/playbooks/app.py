"""Playbooks entrypoint. Developed by: Marc Bteich."""
from common.app_factory import create_service_app, run_service
from database.migrate import upgrade_action_history
from services.playbooks.routes import playbooks_bp
from services.playbooks.routes_recommendations import recommendations_bp

# Sprint II (Zoulfikar Shokor): recommendation endpoint, and GET /ready checks the services Playbooks needs
# (Users to verify assignees, Logs to archive history before deletion, Incidents for recommendations;
# Assets is optional: without it a recommendation simply has no criticality bonus).
app=create_service_app('playbooks',playbooks_bp,recommendations_bp,dependencies=('users','logs','incidents'))
with app.app_context():
    upgrade_action_history()
if __name__=='__main__':
    run_service(app)
