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


def caminho_revisao(pdf_path):
    """Arquivo de aviso que acompanha o PDF: focus_AAAA-MM-DD.revisar."""
    return Path(pdf_path).with_suffix(".revisar")


def registrar_revisao(pdf_path, bloqueados):
    """Grava (ou apaga) o aviso de revisão ao lado do PDF baixado.

    Com 401 no caminho, grava o .revisar listando as datas bloqueadas.
    Sem 401, apaga um .revisar antigo da mesma data, se houver.
    """
    aviso = caminho_revisao(pdf_path)
    if not bloqueados:
        aviso.unlink(missing_ok=True)
        return
    linhas = [
        "O BCB negou acesso (HTTP 401) a boletim(ns) mais recente(s) que este:",
        *(f"- {dia:%d/%m/%Y}: {url}" for dia, url in bloqueados),
        "O resumo pode estar desatualizado.",
    ]
    aviso.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def baixar(dest, hoje=None, feriados=None):
    """Baixa o Focus mais recente para a pasta `dest`.

    Parte da última sexta (o boletim leva a data da sexta em que a coleta
    termina, mas o BCB só o libera na segunda seguinte) e, se o PDF não
    existir, recua um dia por vez, pulando fins de semana e feriados, até
    MAX_TENTATIVAS datas. Quando a sexta é feriado, o BCB publica no dia útil
    anterior (ex.: quinta), e o recuo já chega nele.

    Recua quando o BCB responde 404 (não publicado) ou 401 (acesso negado).
    Se algum 401 aconteceu antes de achar o PDF, o boletim baixado pode não
    ser o mais recente: grava ao lado dele um arquivo focus_AAAA-MM-DD.revisar
    explicando o motivo, para a Routine marcar [REVISAR] no assunto.
    Qualquer outra falha (403, 5xx, conteúdo que não é PDF, erro de rede)
    interrompe na hora.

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
    bloqueados = []  # (data, url) que responderam 401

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
            registrar_revisao(caminho, bloqueados)
            return dia, caminho

        # 404 = não houve publicação nesse dia: recua e tenta o dia anterior
        if resp.status_code == 404:
            erros.append(f"{dia}: HTTP 404 (não publicado)")
            dia -= timedelta(days=1)
            continue

        # 401 = o BCB negou acesso; em geral o boletim existe mas ainda não
        # foi liberado (ex.: o da sexta, antes da segunda). Recua, mas anota
        # para avisar que o PDF baixado talvez não seja o mais recente.
        if resp.status_code == 401:
            erros.append(f"{dia}: HTTP 401 (acesso negado)")
            bloqueados.append((dia, url))
            dia -= timedelta(days=1)
            continue

        # Qualquer outra resposta (403, 5xx, 200 sem PDF) indica um problema
        # que não sabemos tratar: para aqui em vez de seguir recuando.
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

    # Avisa no log se o boletim pode não ser o mais recente
    aviso = caminho_revisao(caminho)
    if aviso.exists():
        print(f"ATENÇÃO: {aviso.name} gerado.")
        print(aviso.read_text(encoding="utf-8"), end="")


if __name__ == "__main__":
    main()
