"""Sentinel Finance backend: Flask application factory."""
from flask import Flask, jsonify
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def create_app(config_object="config.Config"):
    app = Flask(__name__)
    app.config.from_object(config_object)

    db.init_app(app)
    CORS(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})

    from .security import Guard, add_headers

    guard = Guard(app.config)
    app.extensions["guard"] = guard
    app.before_request(guard.check_request)
    app.after_request(add_headers)

    from .routes.health import bp as health_bp
    from .routes.payments import bp as payments_bp

    app.register_blueprint(health_bp, url_prefix="/api")
    app.register_blueprint(payments_bp, url_prefix="/api")

    # Consistent JSON errors for the frontend.
    @app.errorhandler(404)
    def not_found(_):
        return jsonify(error="not_found", message="Resource not found"), 404

    @app.errorhandler(405)
    def wrong_method(_):
        return jsonify(error="method_not_allowed", message="Method not allowed"), 405

    @app.errorhandler(413)
    def too_large(_):
        return jsonify(error="file_too_large", message="Uploaded file is too large"), 413

    @app.errorhandler(500)
    def server_error(_):
        return jsonify(error="server_error", message="Unexpected server error"), 500

    with app.app_context():
        from . import models  # noqa: F401  (registers tables as models are added)
        from .models.migrate import upgrade
        upgrade(db.engine)
        db.create_all()

    return app
