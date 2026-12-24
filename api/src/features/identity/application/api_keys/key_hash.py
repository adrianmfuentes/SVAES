import hashlib


def hash_api_key(raw_key: str, pepper: str) -> str:
    """Hash con sal global (pepper): la clave en claro nunca se persiste."""
    return hashlib.pbkdf2_hmac("sha256", raw_key.encode(), pepper.encode(), 100000).hex()
