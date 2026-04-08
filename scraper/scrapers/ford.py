"""
Scraper — Ford Brasil
Fonte: https://www.ford.com.br
"""

from typing import Optional
from .base import BaseScraper

FONTE_BASE = "https://www.ford.com.br"


class FordScraper(BaseScraper):
    """
    Coleta especificações técnicas do site oficial Ford Brasil.
    Veículo de referência: Ford Ranger Raptor.
    """

    def coletar(self, model: str, version: str) -> Optional[dict]:
        # TODO: implementar com Playwright
        raise NotImplementedError("FordScraper.coletar() ainda não implementado")
