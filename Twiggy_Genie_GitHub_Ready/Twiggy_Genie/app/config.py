"""Settings, read from environment variables (and an optional .env file)."""
import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

if (ROOT / ".env").exists():
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


def db_path() -> str:
    return os.environ.get("TG_DB_PATH", str(ROOT / "data" / "twiggy.db"))


def jwt_secret() -> str:
    if os.environ.get("JWT_SECRET"):
        return os.environ["JWT_SECRET"]
    path = Path(db_path()).parent / ".jwt_secret"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(secrets.token_hex(32))
    return path.read_text().strip()


TOKEN_HOURS = 24
CONFIRMATION_SECONDS = 300
HIGH_VALUE_LIMIT = 2000
EVAL_API_ENABLED = os.environ.get("EVAL_API_ENABLED", "1") == "1"
LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
LLM_MODEL = os.environ.get("LLM_MODEL", "gpt-4o-mini")
