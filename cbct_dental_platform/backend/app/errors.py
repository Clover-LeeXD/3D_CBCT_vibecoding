import logging
from typing import Any

from flask import Flask, jsonify

log = logging.getLogger(__name__)


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(400)
    def bad_request(err: Exception):
        return _json_error(400, str(err) or "Bad request")

    @app.errorhandler(404)
    def not_found(_err: Exception):
        return _json_error(404, "Resource not found")

    @app.errorhandler(413)
    def too_large(_err: Exception):
        return _json_error(413, "Upload too large")

    @app.errorhandler(500)
    def internal(err: Exception):
        log.exception("Unhandled error: %s", err)
        return _json_error(500, "Internal server error")


def _json_error(code: int, message: str):
    body: dict[str, Any] = {"error": message, "status": code}
    return jsonify(body), code
