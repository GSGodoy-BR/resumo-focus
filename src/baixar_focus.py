"""Baixa o PDF mais recente do Boletim Focus do site do Banco Central.

Uso:
    python src/baixar_focus.py
"""

from datetime import date, datetime, timedelta
from pathlib import Path

import requests
from openpyxl import load_workbook

# Pasta raiz do projeto (um nível acima de src/)
RAIZ = Path(__file__).resolve().parent.parent

# Padrão de URL do PDF; a data entra no formato AAAAMMDD (sem hífens)
URL_FOCUS = "https://www.bcb.gov.br/content/focus/focus/R{data}.pdf"

# Planilha com os feriados nacionais (aba "Feriados", datas na coluna A)
ARQ_FERIADOS = RAIZ / "data" / "feriados_nacionais.xlsx"

# Número máximo de datas a tentar antes de desistir
MAX_TENTATIVAS = 7

# User-Agent de navegador: alguns servidores recusam requisições sem ele
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    )
}


def ultima_sexta(hoje):
    """Retorna a sexta-feira mais recente, contando o próprio `hoje`.

    Se `hoje` já for sexta, retorna o próprio `hoje`.
    """
    # weekday(): segunda = 0, ..., sexta = 4, ..., domingo = 6.
    # (weekday - 4) % 7 dá quantos dias se passaram desde a última sexta.
    dias_para_tras = (hoje.weekday() - 4) % 7
    return hoje - timedelta(days=dias_para_tras)


def carregar_feriados(arquivo=ARQ_FERIADOS):
    """Lê a planilha de feriados e devolve um conjunto de datas (date)."""
    wb = load_workbook(arquivo, read_only=True)
    try:
        aba = wb["Feriados"]
        feriados = set()
        # Pula o cabeçalho (linha 1) e lê só a coluna A (Data)
        for (valor,) in aba.iter_rows(min_row=2, max_col=1, values_only=True):
            if isinstance(valor, datetime):
                feriados.add(valor.date())
            elif isinstance(valor, date):
                feriados.add(valor)
        return feriados
    finally:
        wb.close()


def eh_dia_util(dia, feriados):
    """Dia útil = não é sábado/domingo e não está na lista de feriados."""
    return dia.weekday() < 5 and dia not in feriados


def baixar(dest, hoje=None, feriados=None):
    """Baixa o Focus mais recente para a pasta `dest`.

    Parte da última sexta (o BCB publica o Focus às sextas) e, se o PDF não
    existir, recua um dia por vez, pulando fins de semana e feriados, até
    MAX_TENTATIVAS datas. Quando a sexta é feriado, o BCB publica no dia útil
    anterior (ex.: quinta), e o recuo já chega nele.

    Só recua quando o BCB responde 404 (não publicado). Qualquer outra falha
    (401, 403, 5xx, conteúdo que não é PDF, erro de rede) interrompe na hora,
    para não entregar um relatório antigo sem aviso.

    Retorna (data_da_publicacao, caminho_do_arquivo).
    Levanta RuntimeError se nenhuma tentativa der certo ou se houver falha.
    """
    hoje = hoje or date.today()
    feriados = carregar_feriados() if feriados is None else feriados

    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)

    dia = ultima_sexta(hoje)
    tentativas = 0
    erros = []

    while tentativas < MAX_TENTATIVAS:
        # Em fim de semana ou feriado não há publicação: nem tenta
        if not eh_dia_util(dia, feriados):
            dia -= timedelta(days=1)
            continue

        tentativas += 1
        url = URL_FOCUS.format(data=dia.strftime("%Y%m%d"))
        try:
            resp = requests.get(url, headers=HEADERS, timeout=30)
        except requests.RequestException as exc:
            # Falha de rede: não recua, porque isso entregaria um relatório
            # antigo sem avisar. Melhor parar e mostrar o erro.
            raise RuntimeError(f"Erro de rede ao acessar {url}: {exc}") from exc

        # Só aceita se o status for 200 e o conteúdo for de fato um PDF
        if resp.status_code == 200 and resp.content.startswith(b"%PDF"):
            caminho = dest / f"focus_{dia.isoformat()}.pdf"
            caminho.write_bytes(resp.content)
            return dia, caminho

        # 404 = não houve publicação nesse dia: recua e tenta o dia anterior
        if resp.status_code == 404:
            erros.append(f"{dia}: HTTP 404 (não publicado)")
            dia -= timedelta(days=1)
            continue

        # Qualquer outra resposta (401 acesso negado, 403, 5xx, 200 sem PDF)
        # indica que o arquivo pode existir mas não foi entregue: para aqui
        # em vez de cair silenciosamente para a semana anterior.
        if resp.status_code == 200:
            motivo = "resposta 200, mas o conteúdo não é PDF"
        else:
            motivo = f"HTTP {resp.status_code}"
        raise RuntimeError(
            f"O BCB não entregou o Focus de {dia:%d/%m/%Y} ({motivo}). "
            f"URL: {url}"
        )

    raise RuntimeError(
        f"Focus não encontrado em {MAX_TENTATIVAS} tentativas:\n  "
        + "\n  ".join(erros)
    )


def main():
    """Baixa o Focus para data/ e mostra caminho e tamanho."""
    data_pub, caminho = baixar(RAIZ / "data")
    tamanho_kb = caminho.stat().st_size / 1024
    print(f"Focus de {data_pub:%d/%m/%Y} salvo em: {caminho}")
    print(f"Tamanho: {tamanho_kb:.1f} KB")


if __name__ == "__main__":
    main()
