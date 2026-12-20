"""Mensajes de excepción sin credenciales, aptos para logs e informes."""

_CREDENTIAL_QUERY_PARAMS = {"key", "token", "api_key", "apikey", "access_token", "secret"}


def safe_exception_message(exc: Exception) -> str:
    """Representación de una excepción segura para loguear.

    `httpx.HTTPStatusError`/`ConnectError` incluyen la URL completa de la
    petición fallida en su `str()`. Algunos conectores (p. ej. Trello)
    autentican vía query string, por lo que esa URL puede llevar la API
    key/token en claro - se redacta antes de loguear.
    """
    request = getattr(exc, "request", None)
    url = getattr(request, "url", None) if request is not None else None
    if url is None:
        response = getattr(exc, "response", None)
        url = getattr(getattr(response, "request", None), "url", None) if response is not None else None
    if url is not None:
        try:
            redacted_query = "&".join(
                f"{k}=***" if k.lower() in _CREDENTIAL_QUERY_PARAMS else f"{k}={v}"
                for k, v in url.params.multi_items()
            )
            safe_url = str(url.copy_with(query=redacted_query.encode() if redacted_query else None))
            return f"{type(exc).__name__}: {safe_url}"
        except Exception:
            return f"{type(exc).__name__} (url redacted)"
    return str(exc)
