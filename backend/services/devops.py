from datetime import datetime

import docker
from docker.errors import APIError, DockerException, NotFound


CHATOPS_PREFIX = "chatops"
CHATOPS_NGINX_PREFIX = "chatops-nginx-"
CHATOPS_IMAGE = "nginx:latest"
CHATOPS_BASE_PORT = 8080


def now():
    """Return a readable timestamp for bot responses."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _docker_message(text, **extra):
    """Create a consistent response payload for the chat UI."""
    payload = {
        "text": text,
        "timestamp": now(),
    }
    payload.update(extra)
    return payload


def _docker_enabled_text(message):
    """Prefix responses so the UI clearly shows Docker mode is active."""
    return f"Docker Mode Enabled 🚀\n{message}"


def _get_docker_client():
    """Connect to Docker and confirm the engine is reachable."""
    client = docker.from_env()
    client.ping()
    return client


def _is_chatops_container(container):
    """Check whether a container belongs to this ChatOps demo."""
    names = getattr(container, "name", "") or ""
    labels = getattr(container, "labels", {}) or {}
    return CHATOPS_PREFIX in names or labels.get("managed-by") == "chatops-bot"


def _list_chatops_containers(client, all_containers=True):
    """Return containers created for this ChatOps dashboard."""
    containers = client.containers.list(all=all_containers)
    chatops_containers = [container for container in containers if _is_chatops_container(container)]
    return sorted(chatops_containers, key=_container_sort_key)


def _list_chatops_running_containers(client):
    """Return only running ChatOps containers."""
    running_containers = [container for container in client.containers.list() if _is_chatops_container(container)]
    return sorted(running_containers, key=_container_sort_key)


def _extract_number(name):
    """Read the numeric suffix from names like chatops-nginx-3."""
    if not name.startswith(CHATOPS_NGINX_PREFIX):
        return None

    suffix = name.replace(CHATOPS_NGINX_PREFIX, "", 1)
    return int(suffix) if suffix.isdigit() else None


def _next_container_number(containers):
    """Use the largest existing container suffix and increment it."""
    numbers = []
    for container in containers:
        number = _extract_number(container.name)
        if number is not None:
            numbers.append(number)
    return max(numbers, default=0) + 1


def _container_sort_key(container):
    """Sort containers by numeric suffix first, then by name."""
    number = _extract_number(container.name)
    return (number if number is not None else 0, container.name)


def _extract_host_port(container):
    """Find the mapped host port for a container when available."""
    try:
        ports = container.attrs.get("NetworkSettings", {}).get("Ports", {})
        for bindings in ports.values():
            if bindings:
                return bindings[0].get("HostPort")
    except (AttributeError, IndexError, KeyError, TypeError):
        return None
    return None


def _serialize_container(container):
    """Convert Docker container metadata into frontend-friendly JSON."""
    container.reload()
    return {
        "id": container.id,
        "short_id": container.short_id,
        "name": container.name,
        "status": container.status,
        "image": container.image.tags[0] if container.image.tags else container.image.short_id,
        "port": _extract_host_port(container),
    }


def _format_container_lines(containers):
    """Format container data into a readable chat response."""
    lines = ["Running Containers:"]
    for index, container in enumerate(containers, start=1):
        port = container["port"] or "Not exposed"
        lines.append(
            f"{index}. {container['name']} -> Status: {container['status']} | Port: {port}"
        )
    return "\n".join(lines)


def _friendly_docker_error(error):
    """Convert Docker connection failures into helpful chat output."""
    return _docker_message(
        _docker_enabled_text("Docker is not available right now."),
        details=(
            "Please make sure Docker Desktop or the Docker daemon is running, "
            "then try again."
        ),
        error=str(error),
    )


def _run_chatops_container(client, container_name, container_port, container_number):
    """Launch a new ChatOps-managed nginx container."""
    return client.containers.run(
        CHATOPS_IMAGE,
        name=container_name,
        ports={"80/tcp": container_port},
        detach=True,
        labels={
            "managed-by": "chatops-bot",
            "chatops-number": str(container_number),
        },
    )


def get_status():
    """Show Docker version plus total and running container counts."""
    try:
        client = _get_docker_client()
        all_containers = client.containers.list(all=True)
        running_containers = client.containers.list()
        version_info = client.version()
        docker_version = version_info.get("Version", "Unknown")

        return _docker_message(
            _docker_enabled_text(
                f"Total containers: {len(all_containers)}\n"
                f"Running containers: {len(running_containers)}\n"
                f"Docker version: {docker_version}"
            ),
            details="Live Docker engine metrics were fetched successfully.",
            stats={
                "total_containers": len(all_containers),
                "running_containers": len(running_containers),
                "docker_version": docker_version,
            },
        )
    except DockerException as error:
        return _friendly_docker_error(error)


def deploy_container():
    """Create a brand-new ChatOps nginx container with a unique name and port."""
    try:
        client = _get_docker_client()
        existing_chatops = _list_chatops_containers(client, all_containers=True)
        container_number = _next_container_number(existing_chatops)
        container_name = f"{CHATOPS_NGINX_PREFIX}{container_number}"
        container_port = CHATOPS_BASE_PORT + (container_number - 1)

        client.images.pull(CHATOPS_IMAGE)
        container = _run_chatops_container(
            client, container_name, container_port, container_number
        )

        return _docker_message(
            _docker_enabled_text(
                f"Container {container_name} deployed at http://localhost:{container_port} 🚀"
            ),
            details="A new nginx container was created on the local Docker engine.",
            service=container.name,
            container=_serialize_container(container),
        )
    except APIError as error:
        explanation = str(error).lower()
        if "port is already allocated" in explanation:
            return _docker_message(
                _docker_enabled_text("Deployment failed because the selected port is already in use."),
                details=(
                    "Docker could not bind the next deployment port. Free the host "
                    "port or run /cleanup before deploying again."
                ),
                error=str(error),
            )
        if "is already in use by container" in explanation:
            try:
                client = _get_docker_client()
                existing_chatops = _list_chatops_containers(client, all_containers=True)
                container_number = _next_container_number(existing_chatops)
                container_name = f"{CHATOPS_NGINX_PREFIX}{container_number}"
                container_port = CHATOPS_BASE_PORT + (container_number - 1)
                container = _run_chatops_container(
                    client, container_name, container_port, container_number
                )

                return _docker_message(
                    _docker_enabled_text(
                        f"Container {container_name} deployed at http://localhost:{container_port} 🚀"
                    ),
                    details=(
                        "Another deployment finished first, so ChatOps retried with "
                        "the next available container number."
                    ),
                    service=container.name,
                    container=_serialize_container(container),
                )
            except APIError as retry_error:
                return _docker_message(
                    _docker_enabled_text("Deployment failed because the generated container name already exists."),
                    details="Run /list or /cleanup to inspect the existing ChatOps containers.",
                    error=str(retry_error),
                )
        return _docker_message(
            _docker_enabled_text("Deployment failed while Docker was creating the container."),
            details="Docker returned an API error during deployment.",
            error=str(error),
        )
    except DockerException as error:
        return _friendly_docker_error(error)


def list_containers():
    """List running ChatOps containers in a human-friendly format."""
    try:
        client = _get_docker_client()
        running_chatops = _list_chatops_running_containers(client)
        container_data = [
            serialized
            for serialized in (_serialize_container(container) for container in running_chatops)
            if serialized["status"] == "running"
        ]

        if not container_data:
            return _docker_message(
                _docker_enabled_text("No active containers."),
                details="Deploy a container with /deploy to see it here.",
                containers=[],
            )

        return _docker_message(
            _docker_enabled_text(_format_container_lines(container_data)),
            details="These are the running ChatOps containers on your Docker engine.",
            containers=container_data,
        )
    except DockerException as error:
        return _friendly_docker_error(error)


def cleanup_containers():
    """Stop and remove every ChatOps container."""
    try:
        client = _get_docker_client()
        containers = _list_chatops_containers(client, all_containers=True)

        if not containers:
            return _docker_message(
                _docker_enabled_text("No ChatOps containers were found to clean up."),
                details="The Docker environment is already clean.",
                removed=[],
            )

        removed_names = []
        for container in containers:
            container.reload()
            if container.status == "running":
                container.stop()
            removed_names.append(container.name)
            container.remove()

        return _docker_message(
            _docker_enabled_text("All ChatOps containers removed successfully 🧹"),
            details=f"Removed {len(removed_names)} container(s): {', '.join(removed_names)}",
            removed=removed_names,
        )
    except DockerException as error:
        return _friendly_docker_error(error)


def get_container_inventory():
    """Return all ChatOps containers for the dashboard panel."""
    try:
        client = _get_docker_client()
        containers = _list_chatops_containers(client, all_containers=True)
        container_data = [_serialize_container(container) for container in containers]
        running = [container for container in container_data if container["status"] == "running"]

        return {
            "success": True,
            "docker_available": True,
            "timestamp": now(),
            "containers": container_data,
            "summary": {
                "total": len(container_data),
                "running": len(running),
                "stopped": len(container_data) - len(running),
            },
            "message": "No active containers." if not container_data else "Container inventory loaded.",
        }
    except DockerException as error:
        return {
            "success": False,
            "docker_available": False,
            "timestamp": now(),
            "containers": [],
            "summary": {
                "total": 0,
                "running": 0,
                "stopped": 0,
            },
            "message": "Docker is not available right now.",
            "error": str(error),
        }


def stop_container(container_id):
    """Stop a single running ChatOps container from the dashboard."""
    try:
        client = _get_docker_client()
        container = client.containers.get(container_id)

        if not _is_chatops_container(container):
            return {
                "success": False,
                "message": "This container is not managed by ChatOps.",
                "timestamp": now(),
            }

        container.reload()
        if container.status != "running":
            return {
                "success": False,
                "message": f"Container {container.name} is already stopped.",
                "timestamp": now(),
            }

        container.stop()
        container.reload()
        payload = _docker_message(
            _docker_enabled_text(f"Container {container.name} stopped successfully."),
            details="The selected container was stopped from the dashboard.",
            container=_serialize_container(container),
        )
        payload["success"] = True
        return payload
    except NotFound:
        return {
            "success": False,
            "message": "Container not found.",
            "timestamp": now(),
        }
    except DockerException as error:
        payload = _friendly_docker_error(error)
        payload["success"] = False
        return payload


def get_logs():
    """Fetch recent logs from the newest running ChatOps container."""
    try:
        client = _get_docker_client()
        running_chatops = _list_chatops_running_containers(client)

        if not running_chatops:
            return _docker_message(
                _docker_enabled_text("No active containers."),
                details="Deploy a container with /deploy, then try /logs again.",
                logs=[],
            )

        target = running_chatops[-1]
        raw_logs = target.logs(tail=20).decode("utf-8", errors="replace").strip()
        log_entries = raw_logs.splitlines() if raw_logs else ["No logs available for this container yet."]

        return _docker_message(
            _docker_enabled_text(f"Showing logs for container: {target.name}"),
            details="These are real Docker logs from the latest running ChatOps container.",
            logs=log_entries,
            service=target.name,
        )
    except DockerException as error:
        return _friendly_docker_error(error)


def restart_container():
    """Restart the newest running ChatOps container."""
    try:
        client = _get_docker_client()
        running_chatops = _list_chatops_running_containers(client)

        if not running_chatops:
            return _docker_message(
                _docker_enabled_text("No active containers."),
                details="Use /deploy first so the bot has a live container to restart.",
            )

        target = running_chatops[-1]
        target.restart()
        target.reload()

        return _docker_message(
            _docker_enabled_text(f"Container restarted successfully.\nContainer: {target.name}"),
            details="Docker restarted the latest running ChatOps container.",
            service=target.name,
            container=_serialize_container(target),
        )
    except DockerException as error:
        return _friendly_docker_error(error)


def check_server_status():
    """Compatibility wrapper used by the command parser."""
    return get_status()


def trigger_deployment():
    """Compatibility wrapper used by the command parser."""
    return deploy_container()


def fetch_logs():
    """Compatibility wrapper used by the command parser."""
    return get_logs()


def restart_service():
    """Compatibility wrapper used by the command parser."""
    return restart_container()
