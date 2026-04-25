from flask import Blueprint, jsonify, request

from services.command_parser import COMMAND_SUGGESTIONS, process_message
from services.devops import get_container_inventory, stop_container


chat_bp = Blueprint("chat", __name__)


@chat_bp.route("/chat", methods=["POST"])
def chat():
    """Receive a user chat message and return a bot response."""
    payload = request.get_json(silent=True) or {}
    message = (payload.get("message") or "").strip()

    if not message:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "Message cannot be empty.",
                    "suggestions": COMMAND_SUGGESTIONS,
                }
            ),
            400,
        )

    result = process_message(message)
    status_code = 200 if result["success"] else 400
    return jsonify(result), status_code


@chat_bp.route("/containers", methods=["GET"])
def containers():
    """Return the current ChatOps container inventory for the dashboard panel."""
    inventory = get_container_inventory()
    status_code = 200 if inventory["success"] else 503
    return jsonify(inventory), status_code


@chat_bp.route("/containers/<container_id>/stop", methods=["POST"])
def stop_selected_container(container_id):
    """Stop a single ChatOps container from the UI."""
    result = stop_container(container_id)
    status_code = 200 if result.get("success") else 400
    return jsonify(result), status_code
