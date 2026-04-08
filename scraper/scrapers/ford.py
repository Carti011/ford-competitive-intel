"""
Scraper — Ford Brasil
Fonte: https://www.ford.com.br

Estratégia:
  1. Playwright navega na página (bypass do bloqueio 403)
  2. Extrai preço do HTML
  3. Localiza e baixa o PDF da ficha técnica via sessão do browser
  4. Parseia o PDF para extrair todas as especificações
"""

import io
import re
from typing import Optional

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
from pdfminer.high_level import extract_text

from .base import BaseScraper

VEICULOS = {
    ("ranger", "raptor"): "https://www.ford.com.br/picapes/ranger-raptor/",
}

# URLs dos PDFs de ficha técnica — fallback fixo quando o link não é encontrado
# dinamicamente na página (o link fica dentro de um dropdown que requer interação)
PDF_FICHAS_TECNICAS = {
    ("ranger", "raptor"): (
        "https://www.ford.com.br/content/dam/Ford/website-assets/latam/br"
        "/nameplate/2025/ranger-raptor/pdf/fbr-ranger-raptor-ficha-tecnica.pdf"
    ),
}


class FordScraper(BaseScraper):
    """
    Coleta especificações técnicas do site oficial Ford Brasil.
    Veículo de referência: Ford Ranger Raptor.
    """

    def coletar(self, modelo: str, versao: str) -> Optional[dict]:
        chave = (modelo.lower().strip(), versao.lower().strip())
        url = VEICULOS.get(chave)

        if url is None:
            raise ValueError(f"Veículo não mapeado para Ford: {modelo} {versao}")

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            contexto = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/122.0.0.0 Safari/537.36"
                )
            )
            pagina = contexto.new_page()

            try:
                pagina.goto(url, wait_until="networkidle", timeout=30000)
            except PlaywrightTimeout:
                # Fallback: aguarda apenas o DOM, sem esperar requisições em background
                pagina.goto(url, wait_until="domcontentloaded", timeout=30000)

            preco = self._extrair_preco(pagina)
            pdf_url = self._localizar_pdf(pagina) or PDF_FICHAS_TECNICAS.get(chave)

            especificacoes = {}
            if pdf_url:
                # Navegação completa ao PDF — passa cookies e Referer corretamente
                pdf_pagina = contexto.new_page()
                try:
                    resposta = pdf_pagina.goto(pdf_url, timeout=30000)
                    if resposta and resposta.ok:
                        texto_pdf = extract_text(io.BytesIO(resposta.body()))
                        especificacoes = self._parsear_pdf(texto_pdf)
                    else:
                        status = resposta.status if resposta else "sem resposta"
                        print(f"Aviso: falha ao baixar PDF ({status}). Specs incompletas.")
                finally:
                    pdf_pagina.close()
            else:
                print("Aviso: PDF da ficha técnica não encontrado. Specs incompletas.")

            browser.close()

        return {
            "marca": "Ford",
            "modelo": "Ranger",
            "versao": "Raptor",
            "ano": 2026,
            "preco_brl": preco,
            "url_fonte": url,
            "especificacoes": especificacoes,
        }

    def _extrair_preco(self, pagina) -> Optional[float]:
        """Extrai o preço exibido na barra de atributos do topo da página."""
        try:
            # Tenta via JavaScript — funciona mesmo se o elemento não estiver "visível"
            texto = pagina.evaluate(
                "() => document.querySelector('.fds-attributes-bar__price')?.textContent"
            )
            if not texto:
                return None
            # "R$ 499.000,00" → 499000.0
            limpo = re.sub(r"[^\d,]", "", texto).replace(".", "").replace(",", ".")
            return float(limpo) if limpo else None
        except Exception:
            return None

    def _localizar_pdf(self, pagina) -> Optional[str]:
        """Localiza o link da ficha técnica em PDF na página."""
        try:
            href = pagina.locator("a[href*='ficha-tecnica.pdf']").first.get_attribute(
                "href", timeout=5000
            )
            if not href:
                return None
            if href.startswith("/"):
                return f"https://www.ford.com.br{href}"
            return href
        except Exception:
            return None

    def _parsear_pdf(self, texto: str) -> dict:
        """
        Extrai especificações técnicas do texto da ficha técnica PDF.
        Campos ausentes recebem "N/D" conforme regra de negócio da Ford.
        """

        def extrair(padrao: str) -> str:
            match = re.search(padrao, texto, re.IGNORECASE | re.MULTILINE)
            return match.group(1).strip() if match else "N/D"

        return {
            # Motor e desempenho
            "motor":           extrair(r"Motor[:\s]+([^\n]+)"),
            "potencia_cv":     extrair(r"Pot[êe]ncia[:\s\(]*([0-9]+\s*cv[^\n]*)"),
            "torque_nm":       extrair(r"Torque[:\s\(]*([0-9]+\s*Nm[^\n]*)"),
            "transmissao":     extrair(r"Transmiss[aã]o[:\s]+([^\n]+)"),
            "tracao":          extrair(r"Tra[çc][aã]o[:\s]+([^\n]+)"),
            "zero_cem_kmh":    extrair(r"0[–\-]\s*100\s*km[/\\]h[:\s]+([^\n]+)"),

            # Suspensão
            "suspensao_dianteira": extrair(r"Suspens[aã]o\s+[Dd]ianteira[:\s]+([^\n]+)"),
            "suspensao_traseira":  extrair(r"Suspens[aã]o\s+[Tt]raseira[:\s]+([^\n]+)"),
            "amortecedores":       extrair(r"Amortecedores?[:\s]+([^\n]+)"),

            # Rodas e pneus
            "rodas_polegadas": extrair(r"Rodas[:\s]+([^\n]+)"),
            "pneus":           extrair(r"Pneus[:\s]+([^\n]+)"),

            # Iluminação
            "farois": extrair(r"Far[oó]is?[:\s]+([^\n]+)"),

            # Modos
            "modos_conducao":    extrair(r"Modos?\s+de\s+[Cc]ondu[çc][aã]o[:\s]+([^\n]+)"),
            "modos_amortecedor": extrair(r"Modos?\s+[Aa]mortecedor[:\s]+([^\n]+)"),

            # Dimensões e capacidades
            "comprimento_mm":      extrair(r"Comprimento[:\s]+([0-9]+)"),
            "largura_mm":          extrair(r"Largura[:\s]+([0-9]+)"),
            "altura_mm":           extrair(r"Altura[:\s]+([0-9]+)"),
            "capacidade_carga_kg": extrair(r"Capacidade\s+de\s+[Cc]arga[:\s]+([^\n]+)"),
            "tanque_litros":       extrair(r"Tanque[:\s]+([0-9]+)"),

            # Freios e direção
            "freios_dianteiros": extrair(r"[Ff]reios?\s+[Dd]ianteiros?[:\s]+([^\n]+)"),
            "freios_traseiros":  extrair(r"[Ff]reios?\s+[Tt]raseiros?[:\s]+([^\n]+)"),
            "direcao":           extrair(r"[Dd]ire[çc][aã]o[:\s]+([^\n]+)"),
        }
