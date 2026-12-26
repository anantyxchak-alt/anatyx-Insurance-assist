"""Shared filesystem path resolution for both local dev and Docker containers.

Inside Docker, `backend/` contents are copied directly into `/app` and
`sample_data/` is mounted at `/app/sample_data`, so naive `parents[3]` math
resolves to `/` instead of `/app`.
"""

from __future__ import annotations

import os
from pathlib import Path


def get_backend_dir() -> Path:
    """Return the backend root directory (`<repo>/backend` locally, `/app` in Docker)."""
    return Path(__file__).resolve().parents[2]


def get_repo_root() -> Path:
    """Return the best-guess repo root directory."""
    backend_dir = get_backend_dir()
    if (backend_dir / "sample_data").exists():
        return backend_dir
    return backend_dir.parent


def get_sample_data_dir() -> Path:
    """Resolve `sample_data/` from env override, container root, or repo root."""
    env_override = os.getenv("SAMPLE_DATA_DIR")
    if env_override:
        return Path(env_override).expanduser().resolve()

    backend_dir = get_backend_dir()
    candidates = [
        backend_dir / "sample_data",
        backend_dir.parent / "sample_data",
        Path("/app/sample_data"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate.resolve()
    return (backend_dir.parent / "sample_data").resolve()


def get_golden_dir() -> Path:
    return get_sample_data_dir() / "golden"


def get_local_data_dir() -> Path:
    env_override = os.getenv("DATA_DIR")
    if env_override:
        return Path(env_override).expanduser().resolve()
    return (get_backend_dir() / ".local_data").resolve()
