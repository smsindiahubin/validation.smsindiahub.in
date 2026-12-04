import os
from pathlib import Path

import environ

_settings_mod = os.environ.get("DJANGO_SETTINGS_MODULE", "config.settings")
if _settings_mod == "config.settings":
    _base_dir = Path(__file__).resolve().parent.parent.parent
    for _candidate in (_base_dir / ".env", _base_dir.parent / ".env"):
        if _candidate.exists():
            environ.Env.read_env(str(_candidate), overwrite=False)
            break

    env_name = os.getenv("DJANGO_ENV", "local").strip().lower()
    if env_name == "production":
        from .production import *
    else:
        from .local import *
