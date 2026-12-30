"""Paginación común de las listas: `skip`/`limit` y cabecera `Link` (RFC 8288)."""
from typing import Annotated

from fastapi import Query, Request, Response

DEFAULT_LIMIT = 100
MAX_LIMIT = 500


class Pagination:
    def __init__(
        self,
        request: Request,
        response: Response,
        skip: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = DEFAULT_LIMIT,
    ) -> None:
        self._url = request.url
        self._response = response
        self.skip = skip
        self.limit = limit

    @property
    def fetch(self) -> int:
        """Un elemento de más, para saber si hay página siguiente sin contar."""
        return self.limit + 1

    def window(self, fetched: list) -> list:
        """Recorta una consulta hecha con `skip` y `fetch`."""
        links = []
        if self.skip:
            links.append(self._link(max(self.skip - self.limit, 0), "prev"))
        if len(fetched) > self.limit:
            links.append(self._link(self.skip + self.limit, "next"))
        if links:
            self._response.headers["Link"] = ", ".join(links)
        return fetched[: self.limit]

    def slice(self, items: list) -> list:
        """Pagina una lista completa."""
        return self.window(list(items)[self.skip : self.skip + self.fetch])

    def _link(self, skip: int, rel: str) -> str:
        url = self._url.include_query_params(skip=skip, limit=self.limit)
        return f'<{url.path}?{url.query}>; rel="{rel}"'
