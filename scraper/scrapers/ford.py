"""
Scraper — Ford Brasil
Fonte: https://www.ford.com.br

Estratégia:
  1. Playwright navega na página (bypass do bloqueio 403)
  2. Extrai preço via JavaScript
  3. Baixa o PDF da ficha técnica interceptando a resposta na camada de rede
  4. Parseia o PDF — o layout é de duas colunas, pdfminer extrai labels primeiro
     e valores depois, em blocos separados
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
            browser = p.chromium.launch(headless=False)
            contexto = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/122.0.0.0 Safari/537.36"
                ),
                extra_http_headers={
                    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8",
                },
            )
            # Patches JS anti-headless: remove navigator.webdriver e simula browser real
            contexto.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3]});
                Object.defineProperty(navigator, 'languages', {get: () => ['pt-BR', 'pt', 'en-US']});
                window.chrome = { runtime: {} };
            """)
            pagina = contexto.new_page()

            try:
                pagina.goto(url, wait_until="networkidle", timeout=30000)
            except PlaywrightTimeout:
                pagina.goto(url, wait_until="domcontentloaded", timeout=30000)

            preco = self._extrair_preco(pagina)
            pdf_url = self._localizar_pdf(pagina) or PDF_FICHAS_TECNICAS.get(chave)

            especificacoes = {}
            if pdf_url:
                pdf_bytes = self._baixar_pdf(contexto, pdf_url, referer=url)
                if pdf_bytes:
                    texto_pdf = extract_text(io.BytesIO(pdf_bytes))
                    especificacoes = self._parsear_pdf(texto_pdf)
                else:
                    print("Aviso: falha ao baixar PDF. Specs incompletas.")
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
        """Extrai o preço via JavaScript — funciona mesmo se o elemento não estiver visível."""
        try:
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

    def _baixar_pdf(self, contexto, pdf_url: str, referer: str = "https://www.ford.com.br") -> Optional[bytes]:
        """
        Baixa o PDF interceptando a resposta na camada de rede antes do Chrome
        processar com o visualizador interno — que substitui os bytes brutos pelo HTML do viewer.
        """
        pdf_bytes = None

        def capturar(route):
            nonlocal pdf_bytes
            resposta = route.fetch(headers={**route.request.headers, "Referer": referer})
            if resposta.ok:
                pdf_bytes = resposta.body()
            route.fulfill(response=resposta)

        pagina = contexto.new_page()
        try:
            pagina.route("**/*.pdf", capturar)
            pagina.goto(pdf_url, timeout=30000)
        except Exception as e:
            print(f"Aviso: erro ao navegar para o PDF: {e}")
        finally:
            pagina.close()

        return pdf_bytes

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
        Extrai especificações do PDF da ficha técnica Ford.

        O PDF tem layout de duas colunas: pdfminer extrai labels primeiro (coluna esquerda),
        depois valores (coluna direita). Os valores numéricos das dimensões aparecem em
        sequência conhecida no final do bloco de specs.
        """
        def extrair(padrao: str, default: str = "N/D") -> str:
            match = re.search(padrao, texto, re.IGNORECASE | re.MULTILINE | re.DOTALL)
            if not match:
                return default
            # Normaliza quebras de linha — sem espaço após "/" (ex: "Lama/\nTerra")
            valor = re.sub(r'(?<=/)\s*\n\s*', '', match.group(1))
            return re.sub(r'\s*\n\s*', ' ', valor).strip()

        specs = {}

        # Motor (extraído da frase descritiva: "Motor 3.0L V6 Bi-turbo de 397 cv...")
        specs["motor"] = extrair(r"Motor\s+([\d\.]+L\s+V\d+\s+Bi[-\s]?turbo)")

        # Desempenho (valores isolados no bloco pós-labels)
        specs["potencia_cv"] = extrair(r"(\d{3})\s*cv")
        specs["torque_nm"]   = extrair(r"(\d{3})\s*Nm")
        specs["tracao"]      = extrair(r"\b(4WD|4x4|AWD|4X4)\b")
        specs["transmissao"] = extrair(
            r"(Autom[aá]tica\s+de\s+\d+\s*\n?\s*velocidades)"
        )

        # Suspensão/amortecedor
        specs["amortecedores"] = extrair(r"Suspens[aã]o\s+(FOX\s+[\d\.\"\u201d\']+[^\n]+)")

        # Modos (seção TECNOLOGIA — "N modos X selecionáveis – lista")
        specs["modos_conducao"]    = extrair(
            r"\d+\s+modos\s+de\s+condu[çc][aã]o\s+selecion[aá]veis\s+[–\-]\s+(.+?)(?:\n\n|\Z)"
        )
        specs["modos_amortecedor"] = extrair(
            r"\d+\s+modos\s+de\s+amortecedor\s+selecion[aá]veis\s+[–\-]\s+(.+?)(?:\n\n|\Z)"
        )
        specs["modos_escapamento"] = extrair(
            r"\d+\s+modos\s+de\s+escapamento\s+selecion[aá]veis\s+[–\-]\s+(.+?)(?:\n\n|\Z)"
        )
        specs["modos_direcao"] = extrair(
            r"\d+\s+modos\s+de\s+dire[çc][aã]o\s+selecion[aá]veis\s+[–\-]\s+(.+?)(?:\n\n|\Z)"
        )

        # Dimensões (bloco de valores após transmissão — ordem fixa no PDF)
        specs.update(self._extrair_dimensoes(texto))

        return specs

    def _extrair_dimensoes(self, texto: str) -> dict:
        """
        O PDF tem layout de duas colunas. Os valores das dimensões aparecem em
        sequência fixa após a transmissão (última linha de performance).

        Ordem fixa no PDF: peso_kg, capacidade_imersao_mm, capacidade_carga_kg,
        tanque_litros, altura_mm, largura_mm, comprimento_mm, distancia_eixos_mm
        """
        campos = [
            "peso_kg",
            "capacidade_imersao_mm",
            "capacidade_carga_kg",
            "tanque_litros",
            "altura_mm",
            "largura_mm",
            "comprimento_mm",
            "distancia_eixos_mm",
        ]

        match = re.search(
            r"Autom[aá]tica\s+de\s+\d+\s*\n?\s*velocidades([\s\S]+)$",
            texto, re.IGNORECASE
        )
        if not match:
            return {c: "N/D" for c in campos}

        bloco = match.group(1)
        valores = re.findall(r'\b(\d{2,4})\b', bloco)

        resultado = {c: "N/D" for c in campos}
        for i, campo in enumerate(campos):
            if i < len(valores):
                resultado[campo] = valores[i]

        return resultado
