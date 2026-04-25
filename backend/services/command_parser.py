from services.devops import (
    check_server_status,
    cleanup_containers,
    fetch_logs,
    list_containers,
    restart_service,
    trigger_deployment,
)


COMMAND_SUGGESTIONS = ["/status", "/deploy", "/list", "/logs", "/restart", "/cleanup"]


def process_message(message):
    """Map slash commands to Docker-backed DevOps actions."""
    command = message.strip().split()[0].lower()

    handlers = {
        "/status": ("status", check_server_status),
        "/deploy": ("deploy", trigger_deployment),
        "/list": ("list", list_containers),
        "/logs": ("logs", fetch_logs),
        "/restart": ("restart", restart_service),
        "/cleanup": ("cleanup", cleanup_containers),
    }

    if command not in handlers:
        return {
            "success": False,
            "command": command,
            "response_type": "error",
            "message": (
                "Invalid command. Try /status, /deploy, /list, /logs, /restart, or /cleanup."
            ),
            "suggestions": COMMAND_SUGGESTIONS,
        }

    response_type, handler = handlers[command]
    response_payload = handler()

    return {
        "success": True,
        "command": command,
        "response_type": response_type,
        "message": response_payload["text"],
        "data": response_payload,
        "suggestions": COMMAND_SUGGESTIONS,
    }
