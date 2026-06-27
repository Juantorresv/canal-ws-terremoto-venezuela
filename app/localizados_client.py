"""Cliente HTTP para el API de Localizados Venezuela."""

from __future__ import annotations

import httpx

from .config import settings
from .models import Localizado, Meta


class LocalizadosClient:
    """Consulta el endpoint /localizados con paginación."""

    def __init__(
        self,
        base_url: str | None = None,
        page_size: int | None = None,
        max_results: int | None = None,
        timeout: float = 20.0,
    ) -> None:
        self.base_url = base_url or settings.localizados_base_url
        self.page_size = page_size or settings.localizados_page_size
        self.max_results = max_results or settings.localizados_max_results
        self.timeout = timeout

    async def _fetch_page(
        self, client: httpx.AsyncClient, query: str, page: int
    ) -> tuple[list[Localizado], Meta]:
        params = {"q": query, "page": page, "limit": self.page_size}
        resp = await client.get(self.base_url, params=params)
        resp.raise_for_status()
        payload = resp.json()
        items = [Localizado.model_validate(d) for d in payload.get("data", [])]
        meta = Meta.model_validate(payload.get("meta", {}))
        return items, meta

    async def search(self, query: str) -> tuple[list[Localizado], int]:
        """Devuelve (resultados, total). Recorre páginas hasta `max_results`.

        `total` es el total real reportado por el API, aunque solo se
        devuelvan los primeros `max_results` registros.
        """
        query = (query or "").strip()
        if not query:
            return [], 0

        results: list[Localizado] = []
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            first_items, meta = await self._fetch_page(client, query, page=1)
            results.extend(first_items)
            total = meta.total

            page = 2
            while (
                len(results) < self.max_results
                and page <= meta.total_pages
                and first_items  # evita bucles si la primera página vino vacía
            ):
                items, _ = await self._fetch_page(client, query, page=page)
                if not items:
                    break
                results.extend(items)
                page += 1

        return results[: self.max_results], total
