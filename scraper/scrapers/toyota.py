"""
Scraper — Toyota Brasil
Fonte: https://www.toyota.com.br
"""

from typing import Optional
from .base import BaseScraper

FONTE_BASE = "https://www.toyota.com.br"


class ToyotaScraper(BaseScraper):
    """
    Coleta especificações técnicas do site oficial Toyota Brasil.
    Veículo alvo: Toyota Hilux GR Sport.
    """

    def coletar(self, model: str, version: str) -> Optional[dict]:
        # TODO: implementar com Playwright
        raise NotImplementedError("ToyotaScraper.coletar() ainda não implementado")
