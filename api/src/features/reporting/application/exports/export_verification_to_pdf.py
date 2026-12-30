import logging
from uuid import UUID
import os
import tempfile

from features.reporting.application.ports.i_report_sources import IReleaseSource, IResultSource
from features.reporting.application.ports.i_report_renderers import IPdfRenderer


_log = logging.getLogger(__name__)


class ExportVerificationToPdf:
    """Genera el informe PDF de una verificación."""

    def __init__(
        self,
        release_repository: IReleaseSource,
        verification_repository: IResultSource,
        pdf_renderer: IPdfRenderer,
    ) -> None:
        self._release_repo = release_repository
        self._verification_repo = verification_repository
        self._pdf_renderer = pdf_renderer

    async def execute(
        self, release_id: UUID, result_id: UUID, lang: str = "es"
    ) -> str:
        result = await self._verification_repo.find_by_id(result_id)
        if not result:
            raise ValueError(f"Verificación no encontrada: {result_id}")

        release   = await self._release_repo.get_by_id(release_id)
        safe_lang = lang if lang in ("es", "en") else "es"
        pdf_path  = os.path.join(
            tempfile.gettempdir(), f"verification_{result_id}_{safe_lang}.pdf"
        )

        await self._pdf_renderer.render(pdf_path, result, release, safe_lang)
        _log.info("PDF exported: result_id=%s", result_id)
        return pdf_path
