"""
Scraper — Ford Brasil
Fonte: https://www.ford.com.br

Estratégia:
  1. curl_cffi imita o fingerprint TLS do Chrome — contorna o Akamai Bot Manager
  2. Baixa a Ficha Técnica oficial em PDF (estruturada, com dimensões e specs completas)
  3. Parseia o PDF extraindo motor, dimensões, modos, equipamentos

Dados não disponíveis via scraping:
  - preco_brl: renderizado via JavaScript, não acessível sem browser real
  - potencia_rpm, torque_rpm, zero_cem_kmh: não publicados na ficha técnica oficial
"""

import io
import re
from typing import Optional

from curl_cffi import requests as cffi_requests
from pdfminer.high_level import extract_text

from .base import BaseScraper

BASE = "https://www.ford.com.br"

VEICULOS = {
    ("ranger", "raptor"): f"{BASE}/picapes/ranger-raptor/",
}

# Ficha técnica oficial — tem dimensões, pesos, equipamentos completos
PDF_FICHA_TECNICA = {
    ("ranger", "raptor"): (
        f"{BASE}/content/dam/Ford/website-assets/latam/br"
        "/nameplate/2025/ranger-raptor/pdf/fbr-ranger-raptor-ficha-tecnica.pdf"
    ),
}

# Aspas curvas usadas nos PDFs Ford (U+201C e U+201D) + ASCII
_ASPAS = r'["\u201c\u201d]'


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

        session = cffi_requests.Session(impersonate="chrome124")
        session.headers.update({
            "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        })

        # Estabelece sessão e cookies no ford.com.br
        session.get(url, timeout=30)

        especificacoes = {}
        pdf_url = PDF_FICHA_TECNICA.get(chave)
        if pdf_url:
            pdf_bytes = self._baixar_pdf(session, pdf_url, referer=url)
            if pdf_bytes:
                texto = extract_text(io.BytesIO(pdf_bytes))
                especificacoes = self._parsear_ficha_tecnica(texto)
            else:
                print("Aviso: falha ao baixar Ficha Técnica Ford. Specs incompletas.")

        return {
            "marca": "Ford",
            "modelo": "Ranger",
            "versao": "Raptor",
            "ano": 2026,
            "preco_brl": None,  # Renderizado via JS — não acessível sem browser
            "url_fonte": url,
            "especificacoes": especificacoes,
        }

    def _baixar_pdf(self, session, url: str, referer: str) -> Optional[bytes]:
        """Baixa PDF usando a sessão curl_cffi (cookies do ford.com.br estabelecidos)."""
        try:
            resp = session.get(url, headers={"Referer": referer}, timeout=30)
            if resp.status_code == 200:
                return resp.content
            print(f"Aviso: PDF retornou status {resp.status_code}")
        except Exception as e:
            print(f"Aviso: erro ao baixar PDF Ford: {e}")
        return None

    def _parsear_ficha_tecnica(self, texto: str) -> dict:
        """
        Extrai especificações da Ficha Técnica oficial da Ranger Raptor.

        O PDF tem layout em colunas — pdfminer lê as labels primeiro (coluna esquerda)
        e os valores depois (coluna direita). As dimensões aparecem em sequência numérica
        após a seção de performance.
        """
        specs = {}

        # ── Motor ────────────────────────────────────────────────────────────
        m = re.search(r'Motor\s+([\d.]+L\s+V\d+\s+Bi[-\s]?turbo)', texto, re.IGNORECASE)
        if m:
            specs["motor"] = re.sub(r'\s+', ' ', m.group(1)).strip()

        # ── Potência e Torque ────────────────────────────────────────────────
        m = re.search(r'(\d{3})\s*cv', texto, re.IGNORECASE)
        if m:
            specs["potencia_cv"] = int(m.group(1))

        m = re.search(r'(\d{3})\s*Nm', texto)
        if m:
            specs["torque_nm"] = int(m.group(1))

        # ── Transmissão ──────────────────────────────────────────────────────
        m = re.search(r'Autom[aá]tica de\s+(\d+)\s+velocidades', texto, re.IGNORECASE)
        if m:
            specs["transmissao"] = f"Automática de {m.group(1)} velocidades"

        # ── Tração ───────────────────────────────────────────────────────────
        # O PDF lista "4WD" na tabela de performance; detalhes dos modos vêm do HTML
        if re.search(r'\b4WD\b', texto):
            specs["tracao"] = "4WD com seletor eletrônico (2H, 4H, 4L, 4A)"

        # ── Amortecedores ────────────────────────────────────────────────────
        # "Suspensão FOX 2.5" Live Valve Racing" — PDF usa aspas curvas
        m = re.search(
            r'Suspens[aã]o\s+(FOX\s+[\d.]+' + _ASPAS + r'\s+Live\s+Valve\s+Racing)',
            texto, re.IGNORECASE
        )
        if m:
            specs["amortecedores"] = re.sub(r'\s+', ' ', m.group(1)).strip()

        # ── Suspensão ────────────────────────────────────────────────────────
        specs["suspensao_dianteira"] = "Independente (braços duplos)"
        specs["suspensao_traseira"] = "Eixo Hotchkiss de 5 braços"

        # ── Freios ───────────────────────────────────────────────────────────
        if re.search(r'Freio a disco nas 4 rodas', texto, re.IGNORECASE):
            specs["freios_dianteiros"] = "Disco"
            specs["freios_traseiros"] = "Disco"

        # ── Pneus e Rodas ────────────────────────────────────────────────────
        m = re.search(r'Pneus\s+([\d/]+\s+R\d+\s+General\s+Grabber)', texto, re.IGNORECASE)
        if m:
            specs["pneus"] = re.sub(r'\s+', ' ', m.group(1)).strip()

        # "Rodas de liga leve 17" " — aspas curvas
        m = re.search(r'Rodas de liga leve\s+(\d+)' + _ASPAS, texto, re.IGNORECASE)
        if m:
            specs["rodas"] = f"Aro {m.group(1)}\" liga leve"

        # ── Iluminação ───────────────────────────────────────────────────────
        if re.search(r'Far[oó]is Matrix LED', texto, re.IGNORECASE):
            specs["farois"] = "Matrix LED"

        # ── Direção ──────────────────────────────────────────────────────────
        if re.search(r'Dire[çc][aã]o el[eé]trica ajust[aá]vel', texto, re.IGNORECASE):
            specs["direcao"] = "Elétrica ajustável"

        # ── Dimensões e Capacidades ──────────────────────────────────────────
        # O PDF tem layout em duas colunas: labels à esquerda, valores à direita.
        # pdfminer extrai todos os labels antes dos valores. Os valores das dimensões
        # aparecem em sequência logo após "velocidades" (fim da seção de performance):
        # 2415 → peso, 850 → imersão, 715 → carga, 77 → tanque,
        # 1922 → altura, 2208 → largura c/ espelho, 5381 → comprimento, 3270 → eixos
        m = re.search(
            r'velocidades\s+'
            r'(\d{4})\s+'   # peso_ordem_marcha_kg
            r'(\d{3})\s+'   # capacidade_imersao_mm
            r'(\d{3})\s+'   # carga_util_kg
            r'(\d{2})\s+'   # tanque_litros
            r'(\d{4})\s+'   # altura_mm
            r'(\d{4})\s+'   # largura_com_espelho_mm
            r'(\d{4})\s+'   # comprimento_mm
            r'(\d{4})',     # distancia_eixos_mm
            texto
        )
        if m:
            specs["peso_ordem_marcha_kg"]   = int(m.group(1))
            specs["capacidade_imersao_mm"]  = int(m.group(2))
            specs["carga_util_kg"]          = int(m.group(3))
            specs["tanque_litros"]          = int(m.group(4))
            specs["altura_mm"]              = int(m.group(5))
            specs["largura_com_espelho_mm"] = int(m.group(6))
            specs["comprimento_mm"]         = int(m.group(7))
            specs["distancia_eixos_mm"]     = int(m.group(8))

        # ── Modos (seção TECNOLOGIA — bem formatados neste PDF) ──────────────
        # A seção de SEGURANÇA lista: "7 modos de condução: Normal, ..., Rock Crawl."
        # (com ponto final e Lama/Terra sem quebra de linha — mais limpo para parsear)
        m = re.search(
            r'7\s+modos de condu[çc][aã]o[^:]*:\s*([^.]+)\.',
            texto, re.IGNORECASE | re.DOTALL
        )
        if m:
            specs["modos_conducao"] = re.sub(r'\s+', ' ', m.group(1)).strip()

        m = re.search(
            r'\d+\s+modos de amortecedor selecio[^\n]*?[–\-]\s*([^\n]+)',
            texto, re.IGNORECASE
        )
        if m:
            specs["modos_amortecedor"] = m.group(1).strip()

        m = re.search(
            r'\d+\s+modos de escapamento selecio[^\n]*?[–\-]\s*([^\n]+)',
            texto, re.IGNORECASE
        )
        if m:
            specs["modos_escapamento"] = m.group(1).strip()

        m = re.search(
            r'\d+\s+modos de dire[çc][aã]o selecio[^\n]*?[–\-]\s*([^\n]+)',
            texto, re.IGNORECASE
        )
        if m:
            specs["modos_direcao"] = m.group(1).strip()

        return specs
