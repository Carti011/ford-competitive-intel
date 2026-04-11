"""
API — Ford FIAP 2026: Inteligência Competitiva Automotiva

Endpoints:
    GET  /veiculos                          — lista todos os veículos salvos
    GET  /veiculos/{marca}/{modelo}/{versao} — busca um veículo específico
    POST /veiculos/coletar                  — dispara o scraper e salva o resultado
"""

import importlib
import os
import sys
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scraper"))

from banco import conectar  # noqa: E402

app = FastAPI(title="Ford FIAP — Inteligência Competitiva")

_origens = ["http://localhost:5173"]
if os.environ.get("FRONTEND_URL"):
    _origens.append(os.environ["FRONTEND_URL"])

app.add_middleware(
    CORSMiddleware,
    allow_origins=_origens,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mapeamento: marca → (módulo, classe)
SCRAPERS = {
    "ford": ("scrapers.ford", "FordScraper"),
    "toyota": ("scrapers.toyota", "ToyotaScraper"),
    "volkswagen": ("scrapers.volkswagen", "VolkswagenScraper"),
}


class SolicitacaoColeta(BaseModel):
    marca: str
    modelo: str
    versao: str


@app.get("/veiculos")
def listar_veiculos():
    """Retorna todos os veículos salvos no banco."""
    with conectar() as conn:
        rows = conn.execute(
            """
            SELECT id, marca, modelo, versao, ano, preco_brl, url_fonte,
                   coletado_em, especificacoes
            FROM veiculos
            ORDER BY marca, modelo, versao
            """
        ).fetchall()
    return list(rows)


@app.get("/veiculos/{marca}/{modelo}/{versao}")
def buscar_veiculo(marca: str, modelo: str, versao: str):
    """Busca um veículo específico pelo trio marca/modelo/versão."""
    with conectar() as conn:
        row = conn.execute(
            """
            SELECT id, marca, modelo, versao, ano, preco_brl, url_fonte,
                   coletado_em, especificacoes
            FROM veiculos
            WHERE lower(marca)  = lower(%(marca)s)
              AND lower(modelo) = lower(%(modelo)s)
              AND lower(versao) = lower(%(versao)s)
            ORDER BY coletado_em DESC
            LIMIT 1
            """,
            {"marca": marca, "modelo": modelo, "versao": versao},
        ).fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Veículo não encontrado")

    return row


@app.post("/veiculos/coletar", status_code=201)
def coletar_veiculo(solicitacao: SolicitacaoColeta):
    """
    Dispara o scraper correspondente à marca solicitada,
    salva o resultado no banco e retorna os dados coletados.
    """
    marca = solicitacao.marca.lower().strip()

    if marca not in SCRAPERS:
        raise HTTPException(
            status_code=400,
            detail=f"Marca não suportada: '{solicitacao.marca}'. Marcas disponíveis: {list(SCRAPERS)}",
        )

    modulo_nome, classe_nome = SCRAPERS[marca]

    try:
        modulo = importlib.import_module(modulo_nome)
        scraper_class = getattr(modulo, classe_nome)
        scraper = scraper_class()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao carregar scraper: {e}")

    try:
        resultado = scraper.coletar(
            modelo=solicitacao.modelo,
            versao=solicitacao.versao,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro durante a coleta: {e}")

    if resultado is None:
        raise HTTPException(status_code=502, detail="Scraper não retornou dados")

    try:
        scraper.salvar(resultado)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao salvar no banco: {e}")

    return resultado
