"""Roda o pipeline do Focus localmente: baixa o PDF e extrai o texto.

Uso:
    python demo.py            # baixa e extrai
    python demo.py --abrir    # idem, e abre o .txt no navegador padrão
"""

import argparse
import sys
import webbrowser
from pathlib import Path

# Pasta raiz do projeto (onde este arquivo está)
RAIZ = Path(__file__).resolve().parent

# Coloca src/ no caminho de import para enxergar os módulos do projeto
sys.path.insert(0, str(RAIZ / "src"))

from baixar_focus import baixar  # noqa: E402  (import depois de ajustar o path)
from extrair_texto import extrair  # noqa: E402


def main(argv=None):
    """Executa as duas etapas em sequência. Retorna o código de saída."""
    parser = argparse.ArgumentParser(
        description="Baixa o Focus mais recente e extrai o texto."
    )
    parser.add_argument(
        "--abrir",
        action="store_true",
        help="abre o .txt gerado no navegador padrão",
    )
    args = parser.parse_args(argv)

    # Etapa 1: baixar o PDF para data/
    _data_pub, pdf_path = baixar(RAIZ / "data")
    tamanho_kb = pdf_path.stat().st_size / 1024
    print(f"[1/2] PDF baixado: {pdf_path.name} ({tamanho_kb:.1f} KB)")

    # Etapa 2: extrair o texto para um .txt ao lado do PDF
    txt_path = extrair(pdf_path)
    print(f"[2/2] Texto extraído: {txt_path}")

    # Opcional: abrir o .txt no navegador (as_uri gera um endereço file:///)
    if args.abrir:
        webbrowser.open(txt_path.resolve().as_uri())

    return 0


if __name__ == "__main__":
    sys.exit(main())
