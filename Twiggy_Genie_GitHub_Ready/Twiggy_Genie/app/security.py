"""Password hashing (PBKDF2) and JWT bearer tokens."""
import hashlib
import hmac
import secrets
import time

import jwt

from . import config
from .db import tx

ITERATIONS = 200_000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"{salt.hex()}${digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    test = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS)
    return hmac.compare_digest(test.hex(), digest)


def make_token(user_id: int) -> str:
    now = int(time.time())
    payload = {"sub": str(user_id), "iat": now, "exp": now + config.TOKEN_HOURS * 3600}
    return jwt.encode(payload, config.jwt_secret(), algorithm="HS256")


def user_id_from_token(token: str) -> int | None:
    try:
        payload = jwt.decode(token, config.jwt_secret(), algorithms=["HS256"],
                             options={"require": ["exp", "sub"]})
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, ValueError):
        return None
    with tx() as db:
        found = db.execute("SELECT 1 FROM users WHERE id=?", (user_id,)).fetchone()
    return user_id if found else None
