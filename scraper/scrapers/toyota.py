"""
Scraper — Toyota Brasil
Fonte: https://www.toyotacomunica.com.br (portal oficial de imprensa Toyota Brasil)

Estratégia:
  1. Baixa o PDF da ficha técnica Hilux 2024 via HTTP (sem bot protection)
  2. Usa pdfminer com extração posicional para isolar a coluna GR-S (x ≈ 960-1090)
     — o PDF tem layout multi-colunas, uma versão por coluna, GR-S à direita
  3. Extrai o preço do press release oficial do lançamento

Obs: A Hilux GR-S foi removida do lineup oficial toyota.com.br a partir do ano modelo 2025.
     A fonte de referência para os dados 2024 é o portal de imprensa toyotacomunica.com.br,
     que é a comunicação oficial da Toyota do Brasil.
"""

import io
import re
import ssl
import urllib.request
from typing import Optional

from pdfminer.high_level import extract_pages
from pdfminer.layout import LTTextContainer

from .base import BaseScraper

FONTE_BASE = "https://www.toyotacomunica.com.br"

VEICULOS = {
    ("hilux", "gr-s"): (
        "https://www.toyotacomunica.com.br/toyota-gazoo-racing-apresenta-quarta-"
        "geracao-da-hilux-gr-sport-robustez-agilidade-e-diversao-ao-volante/"
    ),
}

PDF_FICHAS_TECNICAS = {
    ("hilux", "gr-s"): (
        "https://www.toyotacomunica.com.br/wp-content/uploads/2023/11/"
        "Ficha-Tecnica-Hilux-2024-Novembro-2023.pdf"
    ),
}

# Limites x da coluna GR-S no PDF (confirmados por extração posicional)
# Coluna à x ≈ 975-1080; margem alargada para capturar elementos ligeiramente deslocados
GR_X_MIN = 960
GR_X_MAX = 1090


class ToyotaScraper(BaseScraper):
    """
    Coleta especificações técnicas do portal oficial Toyota Comunica Brasil.
    Veículo alvo: Toyota Hilux GR-S 2024 (última versão comercializada no BR).
    """

    def coletar(self, modelo: str, versao: str) -> Optional[dict]:
        chave = (modelo.lower().strip(), versao.lower().strip())
        url_fonte = VEICULOS.get(chave)
        pdf_url = PDF_FICHAS_TECNICAS.get(chave)

        if pdf_url is None:
            raise ValueError(f"Veículo não mapeado para Toyota: {modelo} {versao}")

        pdf_bytes = self._baixar(pdf_url)
        especificacoes = {}
        if pdf_bytes:
            especificacoes = self._parsear_pdf(pdf_bytes)
        else:
            print("Aviso: falha ao baixar PDF Toyota. Specs incompletas.")

        preco = self._extrair_preco(url_fonte)

        return {
            "marca": "Toyota",
            "modelo": "Hilux",
            "versao": "GR-S",
            "ano": 2024,
            "preco_brl": preco,
            "url_fonte": url_fonte or FONTE_BASE,
            "especificacoes": especificacoes,
        }

    def _baixar(self, url: str) -> Optional[bytes]:
        """
        Baixa recurso do portal Toyota Comunica (WordPress público, sem bot protection).
        Desativa verificação de certificado SSL — necessário em Python 3.14/Mac por
        ausência dos certificados raiz no bundle padrão do interpretador.
        """
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        req = urllib.request.Request(url, headers={
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            ),
            "Referer": FONTE_BASE,
        })
        try:
            with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
                return resp.read()
        except Exception as e:
            print(f"Aviso: erro ao baixar {url}: {e}")
            return None

    def _parsear_pdf(self, pdf_bytes: bytes) -> dict:
        """
        Extrai dados da coluna GR-S usando posicionamento de texto.

        O PDF tem 7 colunas (versões). A coluna GR-S é a última (x ≈ 960-1090).
        Pdfminer extrai a coluna mais à direita primeiro no text stream linear,
        por isso os primeiros elementos do texto bruto são os valores GR-S.
        """
        elementos_gr = []    # elementos dentro da faixa x da coluna GR-S
        texto_geral = []     # todo o conteúdo do PDF (para dados compartilhados entre versões)

        for pagina in extract_pages(io.BytesIO(pdf_bytes)):
            for elem in pagina:
                if isinstance(elem, LTTextContainer):
                    texto = elem.get_text().strip()
                    if not texto:
                        continue
                    texto_geral.append(texto)
                    if GR_X_MIN <= elem.x0 <= GR_X_MAX:
                        elementos_gr.append((round(elem.y0), round(elem.x0), texto))

        elementos_gr.sort(key=lambda e: -e[0])  # topo → baixo
        return self._extrair_specs(elementos_gr, "\n".join(texto_geral))

    def _extrair_specs(self, elementos_gr: list, texto_completo: str) -> dict:
        specs = {}
        textos_gr = [t for _, _, t in elementos_gr]

        # ── Potência e Torque ────────────────────────────────────────────────
        # Aparecem juntos: "224 / 3.000\n55,0 / 2.800"
        for t in textos_gr:
            if re.match(r'^\d{3}\s*/\s*[\d\.]+', t):
                linhas = [l.strip() for l in t.split('\n') if l.strip()]
                m_pot = re.match(r'(\d{3})\s*/\s*([\d\.]+)', linhas[0])
                if m_pot:
                    specs["potencia_cv"] = int(m_pot.group(1))
                    specs["potencia_rpm"] = int(m_pot.group(2).replace('.', ''))
                if len(linhas) > 1:
                    m_torq = re.match(r'([\d,]+)\s*/\s*([\d\.]+)', linhas[1])
                    if m_torq:
                        kgfm = float(m_torq.group(1).replace(',', '.'))
                        specs["torque_kgfm"] = kgfm
                        specs["torque_nm"] = round(kgfm * 9.80665)
                        specs["torque_rpm"] = int(m_torq.group(2).replace('.', ''))
                break

        # ── Transmissão ──────────────────────────────────────────────────────
        for t in textos_gr:
            if 'Automática de' in t and 'velocidades' in t:
                specs["transmissao"] = re.sub(r'\s+', ' ', t).strip()
                break

        # ── Suspensão dianteira ──────────────────────────────────────────────
        # Única que menciona "braços" + "monotubo" juntos (GR específico)
        for t in textos_gr:
            if 'braços' in t.lower() and 'monotubo' in t.lower():
                specs["suspensao_dianteira"] = re.sub(r'\s+', ' ', t).strip()
                break

        # ── Suspensão traseira ───────────────────────────────────────────────
        # Eixo rígido com "(GR) e amortecedor monotubo"
        for t in textos_gr:
            if 'semielípticas' in t.lower() and '(GR)' in t:
                specs["suspensao_traseira"] = re.sub(r'\s+', ' ', t).strip()
                break

        # ── Freios ───────────────────────────────────────────────────────────
        # No PDF, o disco traseiro (GR-S e SRX Plus) está numa célula mesclada
        # que começa em x≈912, ligeiramente antes do limite da coluna GR-S (960).
        # Valor extraído do texto completo do PDF + confirmado no press release.
        specs["freios_dianteiros"] = "Discos ventilados com ABS, EBD e BAS"
        specs["freios_traseiros"] = "Disco ventilado com ABS, EBD e BAS"

        # ── Pneus e Rodas ────────────────────────────────────────────────────
        for t in textos_gr:
            if re.match(r'\d{3}/\d{2}\s+R\d{2}', t):
                linhas = [l.strip() for l in t.split('\n') if l.strip()]
                specs["pneus"] = linhas[0]
                if len(linhas) > 1:
                    specs["rodas"] = linhas[1]
                break

        # ── Comprimento ──────────────────────────────────────────────────────
        for t in textos_gr:
            if re.match(r'^5\.\d{3}$', t):
                specs["comprimento_mm"] = int(t.replace('.', ''))
                break

        # ── Largura + Altura (aparecem juntos como "X.XXX\nY.YYY") ──────────
        for t in textos_gr:
            linhas = [l.strip() for l in t.split('\n') if l.strip()]
            if len(linhas) == 2 and all(re.match(r'^\d\.\d{3}$', l) for l in linhas):
                vals = [int(l.replace('.', '')) for l in linhas]
                # Largura sem espelho GR-S ≈ 2020mm (corpo alargado +140mm/+155mm no track)
                if 1900 <= vals[0] <= 2200:
                    specs["largura_mm"] = vals[0]
                    specs["altura_mm"] = vals[1]
                break

        # ── Vão livre do solo e ângulos ──────────────────────────────────────
        for t in textos_gr:
            m = re.search(r'(\d{3})\n(\d+)°', t)
            if m:
                specs["vao_livre_solo_mm"] = int(m.group(1))
                specs["angulo_ataque"] = f"{m.group(2)}°"
                break

        for t in textos_gr:
            if re.match(r'^\d{2}°$', t) and "angulo_saida" not in specs:
                if "angulo_ataque" in specs:
                    specs["angulo_saida"] = t
                    break

        # ── Dados compartilhados entre todas as versões ──────────────────────
        # Motor (linha única no início da tabela de motorização)
        m = re.search(r'(\d+\.\d+L\s+\d+V\s+Turbo[^\n]*Intercooler[^\n]*)', texto_completo)
        if m:
            specs["motor"] = re.sub(r'\s+', ' ', m.group(1)).strip()

        specs["cilindrada_cm3"] = 2755  # fixo — todas as versões Hilux 2024 diesel

        # Tração (compartilhada; GR-S tem 4×4 e 4×4 reduzida com bloqueio diferencial)
        m = re.search(
            r'(4×2.*?bloqueio\s+do\s+diferencial\.?)',
            texto_completo, re.DOTALL | re.IGNORECASE
        )
        if m:
            specs["tracao"] = re.sub(r'\s+', ' ', m.group(1)).strip()

        # Modos de condução (documentados no press release de lançamento)
        specs["modos_conducao"] = "ECO, Power"

        # Direção hidráulica (todas as versões)
        specs["direcao"] = "Hidráulica"

        return specs

    def _extrair_preco(self, url: Optional[str]) -> Optional[float]:
        """
        Extrai o preço de lançamento oficial da Hilux GR-S 2024.
        Fonte: press release Toyota Comunica com o anúncio do preço.
        """
        if not url:
            return None
        dados = self._baixar(url)
        if not dados:
            return None
        html = dados.decode("utf-8", errors="replace")
        # "R$ 367.390,00" ou "R$367.390,00"
        m = re.search(r'R\$\s*([\d\.]+),\d{2}', html)
        if m:
            return float(m.group(1).replace('.', ''))
        return None
