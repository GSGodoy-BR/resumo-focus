"""Extrai o texto de um PDF do Boletim Focus e salva como .txt.

Uso:
    python src/extrair_texto.py                # usa o focus_*.pdf mais recente de data/
    python src/extrair_texto.py --pdf caminho.pdf
"""

import argparse
import sys
from pathlib import Path

import pdfplumber

# Pasta raiz do projeto (um nível acima de src/)
RAIZ = Path(__file__).resolve().parent.parent
PASTA_DADOS = RAIZ / "data"


def extrair(pdf_path):
    """Extrai o texto de todas as páginas do PDF e salva ao lado dele.

    O .txt tem o mesmo nome do PDF (só troca a extensão) e é gravado em UTF-8.
    Retorna o caminho do .txt.
    """
    pdf_path = Path(pdf_path)
    paginas = []

    with pdfplumber.open(pdf_path) as pdf:
        for pagina in pdf.pages:
            # extract_text() devolve None em página sem texto (ex.: só imagem)
            paginas.append(pagina.extract_text() or "")

    # Uma linha em branco entre páginas, para não colar o fim de uma
    # no começo da outra
    texto = "\n\n".join(paginas)

    txt_path = pdf_path.with_suffix(".txt")
    txt_path.write_text(texto, encoding="utf-8")
    return txt_path


def pdf_mais_recente(pasta=PASTA_DADOS):
    """Devolve o focus_*.pdf mais recente da pasta, ou None se não houver.

    Como os nomes seguem focus_AAAA-MM-DD.pdf, a ordem alfabética coincide
    com a ordem das datas de publicação; o último é o mais recente.
    """
    pdfs = sorted(Path(pasta).glob("focus_*.pdf"))
    return pdfs[-1] if pdfs else None


def main(argv=None):
    """Interface de linha de comando. Retorna o código de saída."""
    parser = argparse.ArgumentParser(
        description="Extrai o texto de um PDF do Focus e salva como .txt."
    )
    parser.add_argument(
        "--pdf",
        help="caminho de um PDF específico (padrão: o focus_*.pdf mais recente de data/)",
    )
    args = parser.parse_args(argv)

    if args.pdf:
        pdf_path = Path(args.pdf)
        if not pdf_path.is_file():
            print(f"Erro: arquivo não encontrado: {pdf_path}", file=sys.stderr)
            return 1
    else:
        pdf_path = pdf_mais_recente()
        if pdf_path is None:
            print(
                f"Erro: nenhum focus_*.pdf encontrado em {PASTA_DADOS}.\n"
                "Rode primeiro: python src/baixar_focus.py",
                file=sys.stderr,
            )
            return 1

    txt_path = extrair(pdf_path)
    print(f"Texto extraído de {pdf_path.name} salvo em: {txt_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
