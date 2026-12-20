"""Shared HTTP client for the booking tools."""

import os
from typing import Any

import httpx


class CineAgentError(RuntimeError):
    """An API or connection failure the agent can report to the user."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


def request(
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    body: dict[str, Any] | None = None,
) -> Any:
    base_url = os.getenv("CINEAGENT_BASE_URL", "http://localhost:8000").rstrip("/")
    try:
        response = httpx.request(
            method, f"{base_url}{path}", timeout=10.0,
            params={key: value for key, value in (params or {}).items() if value is not None},
            json=body,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as error:
        try:
            payload = error.response.json()
        except ValueError:
            payload = None
        detail = payload.get("detail") if isinstance(payload, dict) else None
        status_code = error.response.status_code
        raise CineAgentError(
            f"{method} {path} returned HTTP {status_code}: {detail or error.response.reason_phrase}",
            status_code,
        ) from error
    except httpx.RequestError as error:
        raise CineAgentError(f"{method} {path} could not reach CineAgent: {error}") from error
    try:
        return response.json()
    except ValueError as error:
        raise CineAgentError(f"{method} {path} returned invalid JSON") from error
