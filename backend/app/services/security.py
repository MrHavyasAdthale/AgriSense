"""Device token handling. The same tokens are used by simulated and real robots (spec 3.7)."""
import hashlib
import hmac
import secrets


def new_device_token() -> str:
    return secrets.token_urlsafe(24)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def token_matches(token: str | None, token_hash: str) -> bool:
    if not token:
        return False
    return hmac.compare_digest(hash_token(token), token_hash)
