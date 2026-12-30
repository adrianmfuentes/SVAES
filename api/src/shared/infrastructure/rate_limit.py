from slowapi import Limiter
from fastapi import Request
import hashlib
import ipaddress

from shared.infrastructure.config import settings

_API_KEY_HDR = "X-API-Key"


def _is_internal(host: str) -> bool:
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return address.is_private or address.is_loopback


def _is_public(host: str) -> bool:
    try:
        return not _is_internal(str(ipaddress.ip_address(host)))
    except ValueError:
        return False


def client_ip(request: Request) -> str:
    """IP del cliente detrás de los proxies internos (nginx, proxy TLS).

    Las cabeceras solo se creen si la conexión llega de una red interna, y
    X-Forwarded-For se lee de derecha a izquierda: lo de la izquierda lo
    escribe el cliente.
    """
    peer = request.client.host if request.client else "127.0.0.1"
    if not _is_internal(peer):
        return peer
    for hop in reversed(request.headers.get("x-forwarded-for", "").split(",")):
        if _is_public(hop.strip()):
            return hop.strip()
    return request.headers.get("x-real-ip") or peer


def _get_api_key_addr(request: Request) -> str:
    raw_key = request.headers.get(_API_KEY_HDR)
    if raw_key:
        return f"apikey:{hashlib.pbkdf2_hmac('sha256', raw_key.encode(), settings.api_key_pepper.encode(), 100000).hex()}"
    return f"ip:{client_ip(request)}"


limiter = Limiter(key_func=client_ip)
api_key_limiter = Limiter(key_func=_get_api_key_addr)

AUTH_RATE = "30/minute"
DEFAULT_RATE = "100/minute"
SEARCH_RATE = "30/minute"
API_KEY_RATE = "100/minute"


def rate_limit_auth():
    return limiter.limit(AUTH_RATE)


def rate_limit_default():
    return limiter.limit(DEFAULT_RATE)


def rate_limit_search():
    return limiter.limit(SEARCH_RATE)


def rate_limit_api_key():
    return api_key_limiter.limit(API_KEY_RATE)