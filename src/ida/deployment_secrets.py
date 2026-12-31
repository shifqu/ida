"""Secrets of the deployment: one file each under /run/secrets, or an environment variable."""

from pathlib import Path

import envyronment as env

SECRETS_DIR = Path("/run/secrets")


def read_secret(name: str, *default: str) -> str:
    """Return a secret from the file that is named like it, else from the environment, else the default.

    Without a default the secret is required. One trailing newline in the file is removed.
    """
    file = SECRETS_DIR / name
    if file.exists():
        return file.read_text(encoding="utf-8").removesuffix("\n")
    return env.read(name, *default)
