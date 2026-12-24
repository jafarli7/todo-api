import os


def get_database_path() -> str:
    return os.getenv("DATABASE_PATH", "tasks.db")


def get_api_keys() -> dict[str, str]:
    """Parse API_KEYS env var of the form 'user_a:key_a,user_b:key_b' into {key: user}."""
    raw = os.getenv("API_KEYS", "")
    mapping: dict[str, str] = {}
    for entry in raw.split(","):
        entry = entry.strip()
        if not entry or ":" not in entry:
            continue
        user, key = entry.split(":", 1)
        user, key = user.strip(), key.strip()
        if user and key:
            mapping[key] = user
    return mapping


def get_rate_limit_per_minute() -> int:
    return int(os.getenv("RATE_LIMIT_PER_MINUTE", "60"))


def get_log_level() -> str:
    return os.getenv("LOG_LEVEL", "INFO").upper()
