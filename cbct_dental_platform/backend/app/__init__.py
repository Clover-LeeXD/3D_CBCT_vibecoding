import logging
import os

from flask import Flask
from flask_cors import CORS

from app.config import Config
from app.errors import register_error_handlers
from app.logging_conf import setup_logging
from app.routes.api import api_bp


def create_app(config_class: type[Config] | None = None) -> Flask:
    setup_logging()
    app = Flask(__name__)
    cfg = config_class or Config
    app.config.from_object(cfg)
    CORS(app, resources={r"/api/*": {"origins": "*"}})
    os.makedirs(app.config["STORAGE_ROOT"], exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    app.register_blueprint(api_bp, url_prefix="/api")
    register_error_handlers(app)
    logging.getLogger(__name__).info("CBCT dental platform backend started")
    return app
