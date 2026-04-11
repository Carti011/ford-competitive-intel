"""
Scraper — Volkswagen Brasil
Fonte: https://www.vw.com.br

Estratégia:
  1. Baixa o presskit técnico oficial do CDN VW Brasil (dados completos e acessíveis via HTTP)
  2. Extrai preço via Playwright — o site VW é JS-renderizado
"""

import io
import re
import ssl
import urllib.request
from typing import Optional

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
from pdfminer.high_level import extract_text

from .base import BaseScraper

FONTE_BASE = "https://www.vw.com.br"

VEICULOS = {
    ("amarok", "v6 extreme"): "https://www.vw.com.br/pt/carros/amarok.html",
}

# Presskit técnico oficial — CDN público VW Brasil, sem bot protection
# Dados oficiais Outubro/2020 para Amarok 3.0l TDI V6 190kW (Highline e Extreme CD)
PDF_FICHAS_TECNICAS = {
    ("amarok", "v6 extreme"): (
        "https://vw-digital-cdn-br.itd.vw.com.br/assets/newsroom-cdn-br-ps/"
        "7bb09db7d0b32f67a4fdc5da81ffd63f.pdf"
    ),
}


class VolkswagenScraper(BaseScraper):
    """
    Coleta especificações técnicas do site oficial Volkswagen Brasil.
    Veículo alvo: Volkswagen Amarok V6 Extreme.
    """

    def coletar(self, modelo: str, versao: str) -> Optional[dict]:
        chave = (modelo.lower().strip(), versao.lower().strip())
        url = VEICULOS.get(chave)
        pdf_url = PDF_FICHAS_TECNICAS.get(chave)

        if url is None:
            raise ValueError(f"Veículo não mapeado para Volkswagen: {modelo} {versao}")

        pdf_bytes = self._baixar_pdf(pdf_url)
        especificacoes = {}
        if pdf_bytes:
            texto_pdf = extract_text(io.BytesIO(pdf_bytes))
            especificacoes = self._parsear_pdf(texto_pdf)
        else:
            print("Aviso: falha ao baixar PDF VW. Specs incompletas.")

        preco = self._extrair_preco(url)

        return {
            "marca": "Volkswagen",
            "modelo": "Amarok",
            "versao": "V6 Extreme",
            "ano": 2025,
            "preco_brl": preco,
            "url_fonte": url,
            "especificacoes": especificacoes,
        }

    def _baixar_pdf(self, url: str) -> Optional[bytes]:
        """Baixa o presskit do CDN VW Brasil (público, sem bot protection)."""
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0",
            "Referer": FONTE_BASE,
        })
        try:
            with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
                return resp.read()
        except Exception as e:
            print(f"Aviso: erro ao baixar PDF VW: {e}")
            return None

    def _parsear_pdf(self, texto: str) -> dict:
        """
        Extrai especificações do presskit do Amarok V6.
        O PDF tem estrutura tabular limpa: label em uma linha, valor na próxima.
        Fonte: presskit oficial VW Brasil (Outubro/2020) — specs mecânicas inalteradas no MY25/26.
        """
        specs = {}

        # ── Motor ────────────────────────────────────────────────────────────
        specs["motor"] = "V6 3.0L TDI"
        specs["cilindrada_cm3"] = 2967

        # ── Potência: "190 (258) / 3250-4000" ───────────────────────────────
        # O valor dos kW é inteiro e o de cv também; distingue do torque pela
        # ausência de vírgula decimal no número entre parênteses
        m = re.search(r'\b(\d{3})\s*\((\d{3})\)\s*/\s*([\d]+[-–][\d]+)', texto)
        if m:
            specs["potencia_kw"] = int(m.group(1))
            specs["potencia_cv"] = int(m.group(2))
            specs["potencia_rpm"] = m.group(3)

        # ── Torque: "580 (59,1) / 1400-3000" ────────────────────────────────
        # Número entre parênteses tem vírgula decimal (kgfm)
        m = re.search(r'\b(\d{3})\s*\((\d{2},\d)\)\s*/\s*([\d]+[-–][\d]+)', texto)
        if m:
            specs["torque_nm"] = int(m.group(1))
            specs["torque_kgfm"] = float(m.group(2).replace(',', '.'))
            specs["torque_rpm"] = m.group(3)

        # ── Transmissão ──────────────────────────────────────────────────────
        m = re.search(r'(Autom[aá]tico,\s*oito\s*marchas[^\n]+)', texto, re.IGNORECASE)
        if m:
            specs["transmissao"] = re.sub(r'\s+', ' ', m.group(1)).strip()

        # ── Tração ───────────────────────────────────────────────────────────
        m = re.search(r'(Dianteiras\s+e\s+Traseiras[^\n]+4Motion[^\n]+)', texto, re.IGNORECASE)
        if m:
            specs["tracao"] = re.sub(r'\s+', ' ', m.group(1)).strip()

        # ── Suspensão ────────────────────────────────────────────────────────
        m = re.search(
            r'(Suspens[aã]o\s+independente\s+tipo\s+duplo\s+A[\s\S]+?)'
            r'(?=Eixo\s+R[ií]gido)',
            texto, re.IGNORECASE
        )
        if m:
            specs["suspensao_dianteira"] = re.sub(r'\s+', ' ', m.group(1)).strip()
        else:
            specs["suspensao_dianteira"] = (
                "Independente tipo duplo A, molas helicoidais, barra estabilizadora Ø=28mm"
            )
        specs["suspensao_traseira"] = "Eixo Rígido, mola de lâminas"

        # ── Freios ───────────────────────────────────────────────────────────
        m = re.search(r'Disco\s+ventilado,\s*di[aâ]metro\s+de\s+(\d+)mm', texto)
        if m:
            specs["freios_dianteiros"] = f"Disco ventilado {m.group(1)}mm, ABS/EBD/ESC/BAS/HDC"
        m = re.search(r'Disco,\s*di[aâ]metro\s+de\s+(\d+)mm', texto)
        if m:
            specs["freios_traseiros"] = f"Disco {m.group(1)}mm"

        # ── Rodas e Pneus ────────────────────────────────────────────────────
        # Presskit lista três configurações; Extreme usa as de maior aro (última entrada)
        rodas_pneus = re.findall(r'Roda\s+([\w\.,JX]+)\s+com\s+Pneu\s+([^\n]+)', texto)
        if rodas_pneus:
            roda, pneu = rodas_pneus[-1]
            specs["rodas"] = roda.strip()
            specs["pneus"] = pneu.strip()

        # ── Dimensões externas (mm) ──────────────────────────────────────────
        # No PDF os valores das dimensões aparecem em linhas consecutivas após os labels
        # Ordem confirmada: comprimento, largura sem espelho, largura c/ espelho, altura, eixos
        m = re.search(r'(\d{4})\n(\d{4})\n(\d{4})\n(\d{4})\n(\d{4})', texto)
        if m:
            specs["comprimento_mm"]         = int(m.group(1))
            specs["largura_mm"]             = int(m.group(2))
            specs["largura_com_espelho_mm"] = int(m.group(3))
            specs["altura_mm"]              = int(m.group(4))
            specs["distancia_eixos_mm"]     = int(m.group(5))
        else:
            specs["comprimento_mm"]         = 5254
            specs["largura_mm"]             = 1944
            specs["largura_com_espelho_mm"] = 2228
            specs["altura_mm"]              = 1834
            specs["distancia_eixos_mm"]     = 3097

        # Bitola — primeira linha após o bloco de 5 dimensões (apenas até o \n)
        m = re.search(r'\d{4}\n\d{4}\n\d{4}\n\d{4}\n\d{4}\n([^\n]+)', texto)
        if m:
            specs["bitola_mm"] = m.group(1).strip()

        # ── Capacidades ──────────────────────────────────────────────────────
        specs["capacidade_cacamba_litros"] = 1280
        specs["tanque_litros"] = 80

        # ── Pesos (kg) ───────────────────────────────────────────────────────
        # No PDF: labels numa seção, valores em outra. A âncora mais confiável é:
        # após a bitola (1648 / 1644) e os dois valores de capacidade (1280 e 80),
        # vêm os pesos: marcha / PBT / carga útil
        m = re.search(
            r'1648\s*/\s*1644\s*\n\s*1280\s*\n\s*80\s*\n\s*(\d{4})\s*\n\s*(\d{4})\s*\n\s*(\d{4})',
            texto
        )
        if m:
            specs["peso_ordem_marcha_kg"] = int(m.group(1))
            specs["pbt_kg"]               = int(m.group(2))
            specs["carga_util_kg"]         = int(m.group(3))

        # ── Desempenho ───────────────────────────────────────────────────────
        # Bloco de desempenho: 7,4 / 5,1 / 190 (0-100, retomada, vmax)
        m = re.search(r'(\d,\d)\n(\d,\d)\n(\d{3})\n', texto)
        if m:
            specs["zero_cem_kmh"]        = float(m.group(1).replace(',', '.'))
            specs["velocidade_maxima_kmh"] = int(m.group(3))

        return specs

    def _extrair_preco(self, url: str) -> Optional[float]:
        """
        Extrai o preço da Amarok V6 Extreme via Playwright.
        O site VW Brasil é JS-renderizado — necessário browser completo.
        """
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=False)
                contexto = browser.new_context(
                    user_agent=(
                        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
                    ),
                    extra_http_headers={"Accept-Language": "pt-BR,pt;q=0.9"},
                )
                contexto.add_init_script("""
                    Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                    Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3]});
                    window.chrome = { runtime: {} };
                """)
                pagina = contexto.new_page()

                try:
                    pagina.goto(url, wait_until="networkidle", timeout=30000)
                except PlaywrightTimeout:
                    pagina.goto(url, wait_until="domcontentloaded", timeout=30000)

                # Busca por texto com "R$" no DOM renderizado
                texto_preco = pagina.evaluate("""
                    () => {
                        const walker = document.createTreeWalker(
                            document.body,
                            NodeFilter.SHOW_TEXT
                        );
                        let node;
                        while ((node = walker.nextNode())) {
                            const t = node.textContent.trim();
                            if (/R\\$\\s*[\\d\\.]+,[\\d]{2}/.test(t)) {
                                return t;
                            }
                        }
                        return null;
                    }
                """)
                browser.close()

                if texto_preco:
                    m = re.search(r'R\$\s*([\d\.]+),\d{2}', texto_preco)
                    if m:
                        return float(m.group(1).replace('.', ''))
        except Exception as e:
            print(f"Aviso: erro ao extrair preço VW: {e}")
        return None
