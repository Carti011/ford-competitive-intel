"""
Ponto de entrada do scraper.

Uso:
    python main.py --brand ford --model ranger --version raptor
    python main.py --brand toyota --model hilux --version "gr-s"
    python main.py --brand volkswagen --model amarok --version "v6 extreme"
"""

import argparse
import sys
from scrapers.ford import FordScraper
from scrapers.toyota import ToyotaScraper
from scrapers.volkswagen import VolkswagenScraper

SCRAPERS = {
    "ford": FordScraper,
    "toyota": ToyotaScraper,
    "volkswagen": VolkswagenScraper,
}


def main():
    parser = argparse.ArgumentParser(description="Scraper de especificações técnicas de veículos")
    parser.add_argument("--brand", required=True, choices=SCRAPERS.keys(), help="Montadora")
    parser.add_argument("--model", required=True, help="Modelo do veículo")
    parser.add_argument("--version", required=True, help="Versão do veículo")
    args = parser.parse_args()

    scraper_class = SCRAPERS[args.brand]
    scraper = scraper_class()

    print(f"Buscando: {args.brand.upper()} {args.model.upper()} {args.version.upper()}")
    resultado = scraper.coletar(modelo=args.model, versao=args.version)

    if resultado is None:
        print("Erro: não foi possível coletar os dados.", file=sys.stderr)
        sys.exit(1)

    print(f"Dados coletados com sucesso. Salvando no banco...")
    scraper.salvar(resultado)
    print("Concluído.")


if __name__ == "__main__":
    main()
