from typing import Protocol

from features.reporting.application.ports.i_report_sources import ReportedRelease, ReportedResult


class IPdfRenderer(Protocol):
    async def render(
        self, path: str, result: ReportedResult, release: ReportedRelease | None, lang: str,
    ) -> None: ...


class ICsvExporter(Protocol):
    async def export(self, path: str, rows: list[dict[str, str]]) -> None: ...
