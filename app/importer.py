"""Guarded fetching of tasks from a remote URL.

The import endpoint makes the server request a client-supplied URL, so every
request is restricted to HTTPS hosts named in `TASK_IMPORT_ALLOWED_HOSTS`
(deny by default), never follows redirects, and is bounded in time and size.
"""

import ipaddress
import json
import os
from urllib.parse import urlsplit

import httpx

ALLOWED_HOSTS_ENV = "TASK_IMPORT_ALLOWED_HOSTS"
MAX_BYTES = 1_000_000
MAX_TASKS = 1000
TIMEOUT = 5.0


class ImportURLError(Exception):
    """Raised when the import URL is not permitted."""


class ImportFetchError(Exception):
    """Raised when the remote fetch fails."""


class ImportPayloadError(Exception):
    """Raised when the fetched body is not a JSON list."""


def _allowed_hosts() -> set[str]:
    raw = os.environ.get(ALLOWED_HOSTS_ENV, "")
    return {host.strip().lower() for host in raw.split(",") if host.strip()}


def validate_import_url(url: str) -> str:
    """Return the URL if it is an https URL to an allowlisted hostname."""
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
        _ = parts.port
    except ValueError as exc:
        raise ImportURLError("invalid URL") from exc
    if parts.scheme != "https" or not host:
        raise ImportURLError("URL must be https with a hostname")
    if parts.username is not None or parts.password is not None:
        raise ImportURLError("userinfo is not allowed")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ImportURLError("IP literals are not allowed")
    if host not in _allowed_hosts():
        raise ImportURLError("host is not allowed")
    return url


def fetch_tasks_json(url: str) -> list:
    """Fetch `url` and return its body parsed as a JSON list."""
    body = bytearray()
    with (
        httpx.Client(timeout=TIMEOUT, follow_redirects=False) as client,
        client.stream("GET", url) as response,
    ):
        if response.status_code != 200:
            raise ImportFetchError(f"unexpected status {response.status_code}")
        for chunk in response.iter_bytes():
            body.extend(chunk)
            if len(body) > MAX_BYTES:
                raise ImportFetchError("response too large")
    try:
        data = json.loads(body)
    except ValueError as exc:
        raise ImportPayloadError("body is not valid JSON") from exc
    if not isinstance(data, list):
        raise ImportPayloadError("body is not a JSON list")
    return data
