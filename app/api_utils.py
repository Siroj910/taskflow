"""Helpers shared by the API blueprints."""
from flask import jsonify, request


def error(message, status, **extra):
    return jsonify(error=message, **extra), status


def json_body():
    """Return the JSON body as a dict, or None if it is missing or not an object."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None
