"""Combined Reports entrypoint. Developed by: Marc Bteich."""
from common.app_factory import create_service_app, run_service
from services.reports.routes_a import reports_a_bp
from services.reports.routes_b import reports_b_bp
from services.reports.routes_breakers import reports_breakers_bp

# Sprint II (Zoulfikar Shokor): circuit-breaker endpoints, and GET /ready checks the six source services.
SOURCES=('users','assets','incidents','threats','logs','vulnerabilities')
app=create_service_app('reports',reports_a_bp,reports_b_bp,reports_breakers_bp,dependencies=SOURCES)
if __name__=='__main__':
    run_service(app)
