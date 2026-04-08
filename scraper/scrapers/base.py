"""
Classe base para todos os scrapers.
Define o contrato que cada montadora deve implementar.
"""

import os
from abc import ABC, abstractmethod
from typing import Optional
import psycopg2
import psycopg2.extras
from dotenv import load_dotenv

load_dotenv()


class BaseScraper(ABC):
    """
    Contrato base para scrapers de montadoras.

    Cada subclasse implementa `coletar()` com a lógica específica do site da montadora.
    A persistência é centralizada aqui para garantir que todos usem o mesmo schema.
    """

    @abstractmethod
    def coletar(self, model: str, version: str) -> Optional[dict]:
        """
        Coleta e normaliza as especificações técnicas do site oficial da montadora.

        Retorna um dicionário no formato esperado pela tabela `vehicles`,
        ou None se os dados não forem encontrados.

        Regras obrigatórias:
        - Nunca inferir ou estimar dados ausentes
        - Campos não encontrados devem ser "N/D" (string)
        - Buscar apenas no domínio oficial brasileiro (.com.br)
        """
        pass

    def salvar(self, dados: dict) -> None:
        """Persiste os dados coletados na tabela veiculos."""
        conn = psycopg2.connect(os.environ["DATABASE_URL"])
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO veiculos (marca, modelo, versao, ano, preco_brl, url_fonte, especificacoes)
                        VALUES (%(marca)s, %(modelo)s, %(versao)s, %(ano)s, %(preco_brl)s, %(url_fonte)s, %(especificacoes)s::jsonb)
                        ON CONFLICT DO NOTHING
                        """,
                        {
                            **dados,
                            "especificacoes": psycopg2.extras.Json(dados["especificacoes"]),
                        },
                    )
        finally:
            conn.close()
