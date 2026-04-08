"""
Scraper — Volkswagen Brasil
Fonte: https://www.vw.com.br
"""

from typing import Optional
from .base import BaseScraper

FONTE_BASE = "https://www.vw.com.br"


class VolkswagenScraper(BaseScraper):
    """
    Coleta especificações técnicas do site oficial Volkswagen Brasil.
    Veículo alvo: Volkswagen Amarok V6.
    """

    def coletar(self, model: str, version: str) -> Optional[dict]:
        # TODO: implementar com Playwright
        raise NotImplementedError("VolkswagenScraper.coletar() ainda não implementado")
