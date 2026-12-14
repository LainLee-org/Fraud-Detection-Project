from flask import Blueprint, current_app, jsonify
from sqlalchemy import text

from .. import db

bp = Blueprint("health", __name__)


@bp.get("/health")
def health():
    """Liveness check used by the frontend to show backend connectivity."""
    try:
        db.session.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return jsonify(
        status="ok" if db_ok else "degraded",
        service="sentinel-finance-api",
        database=db_ok,
        simulation_mode=current_app.config["SIMULATION_MODE"],
        notice="All data is synthetic. Payment decisions are simulated; no real money moves.",
    )
