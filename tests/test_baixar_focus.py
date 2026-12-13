"""Testes de src/baixar_focus.py.

Offline:   pytest -m "not network"
Completo:  pytest
"""

import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

# Coloca src/ no caminho de import, como no demo.py
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

import baixar_focus  # noqa: E402
from baixar_focus import baixar, ultima_sexta  # noqa: E402


# ---------------------------------------------------------------------------
# Testes puros de ultima_sexta (sem rede)
# Referência: 04/12/2026 e 11/12/2026 são sextas-feiras.
# ---------------------------------------------------------------------------

def test_segunda_volta_para_sexta_anterior():
    # Segunda 14/12/2026 (dia em que o Action roda) -> sexta 11/12/2026
    assert ultima_sexta(date(2026, 12, 14)) == date(2026, 12, 11)


def test_quinta_volta_para_sexta_da_semana_passada():
    # Quinta 10/12/2026 -> sexta 04/12/2026
    assert ultima_sexta(date(2026, 12, 10)) == date(2026, 12, 4)


def test_sexta_retorna_o_proprio_dia():
    # Se hoje já é sexta (11/12), a resposta é o próprio dia
    assert ultima_sexta(date(2026, 12, 11)) == date(2026, 12, 11)


def test_domingo_volta_dois_dias():
    # Domingo 13/12/2026 -> sexta 11/12/2026
    assert ultima_sexta(date(2026, 12, 13)) == date(2026, 12, 11)


def test_varredura_60_dias_sempre_sexta_recente():
    # Para 60 dias seguidos, o retorno deve ser sempre uma sexta,
    # no máximo igual à data dada e no máximo 6 dias antes dela
    inicio = date(2026, 11, 1)
    for i in range(60):
        dia = inicio + timedelta(days=i)
        resultado = ultima_sexta(dia)
        assert resultado.weekday() == 4, f"{dia}: {resultado} não é sexta"
        assert resultado <= dia, f"{dia}: {resultado} está no futuro"
        assert (dia - resultado).days <= 6, f"{dia}: recuou demais ({resultado})"


# ---------------------------------------------------------------------------
# Comportamento de baixar() com o site simulado (sem rede)
# ---------------------------------------------------------------------------

class RespostaFalsa:
    """Imita o objeto de resposta do requests."""

    def __init__(self, status_code, content=b""):
        self.status_code = status_code
        self.content = content


def test_sexta_feriado_baixa_quinta(tmp_path, monkeypatch):
    # 20/11/2026 (sexta) é feriado: o BCB publicou na quinta 19/11.
    # O script não deve nem pedir a sexta, e deve achar a quinta.
    urls_pedidas = []

    def get_falso(url, **kwargs):
        urls_pedidas.append(url)
        if url.endswith("R20261119.pdf"):
            return RespostaFalsa(200, b"%PDF-1.4 conteudo")
        return RespostaFalsa(404)

    monkeypatch.setattr(baixar_focus.requests, "get", get_falso)
    data_pub, caminho = baixar(
        tmp_path, hoje=date(2026, 11, 23), feriados={date(2026, 11, 20)}
    )

    assert data_pub == date(2026, 11, 19)
    assert caminho.name == "focus_2026-11-19.pdf"
    assert urls_pedidas == [baixar_focus.URL_FOCUS.format(data="20261119")]


def test_401_recua_e_gera_aviso_de_revisao(tmp_path, monkeypatch):
    # 11/12 responde 401 (acesso negado); 04/12 existe.
    # Deve baixar 04/12 e gravar focus_2026-12-04.revisar citando 11/12.
    def get_falso(url, **kwargs):
        if url.endswith("R20261211.pdf"):
            return RespostaFalsa(401)
        if url.endswith("R20261204.pdf"):
            return RespostaFalsa(200, b"%PDF-1.4 conteudo")
        return RespostaFalsa(404)

    monkeypatch.setattr(baixar_focus.requests, "get", get_falso)
    data_pub, caminho = baixar(tmp_path, hoje=date(2026, 12, 14), feriados=set())

    assert data_pub == date(2026, 12, 4)
    aviso = tmp_path / "focus_2026-12-04.revisar"
    assert aviso.is_file()
    assert "11/12/2026" in aviso.read_text(encoding="utf-8")


def test_sem_401_nao_gera_aviso_e_apaga_antigo(tmp_path, monkeypatch):
    # Um .revisar antigo da mesma data some quando o download sai limpo
    antigo = tmp_path / "focus_2026-12-11.revisar"
    antigo.write_text("aviso velho", encoding="utf-8")
    monkeypatch.setattr(
        baixar_focus.requests,
        "get",
        lambda url, **kw: RespostaFalsa(200, b"%PDF-1.4 conteudo"),
    )
    baixar(tmp_path, hoje=date(2026, 12, 14), feriados=set())
    assert not antigo.exists()


def test_401_em_todas_as_tentativas_levanta_erro(tmp_path, monkeypatch):
    monkeypatch.setattr(
        baixar_focus.requests, "get", lambda url, **kw: RespostaFalsa(401)
    )
    with pytest.raises(RuntimeError, match="não encontrado"):
        baixar(tmp_path, hoje=date(2026, 12, 14), feriados=set())


def test_resposta_403_interrompe(tmp_path, monkeypatch):
    # Outras falhas continuam interrompendo na hora, sem recuar
    monkeypatch.setattr(
        baixar_focus.requests, "get", lambda url, **kw: RespostaFalsa(403)
    )
    with pytest.raises(RuntimeError, match="HTTP 403"):
        baixar(tmp_path, hoje=date(2026, 12, 14), feriados=set())


# ---------------------------------------------------------------------------
# Teste com download real (precisa de internet)
# ---------------------------------------------------------------------------

# Até onde o download pode recuar: a última sexta fica até 6 dias atrás,
# e depois o script testa até 7 dias úteis para trás (pulando fins de
# semana e feriados). 21 dias corridos cobre isso com folga.
JANELA_MAXIMA_DIAS = 21


@pytest.mark.network
def test_baixar_pdf_real(tmp_path):
    hoje = date.today()
    data_pub, caminho = baixar(tmp_path)

    # O arquivo foi criado na pasta pedida
    assert caminho.is_file()
    assert caminho.parent == tmp_path

    # É um PDF de verdade e não um arquivo vazio ou truncado
    conteudo = caminho.read_bytes()
    assert conteudo.startswith(b"%PDF")
    assert len(conteudo) > 50 * 1024

    # O nome segue a convenção focus_AAAA-MM-DD.pdf com a data da publicação
    assert caminho.name == f"focus_{data_pub.isoformat()}.pdf"

    # A data não está no futuro nem antiga demais
    assert data_pub <= hoje
    assert (hoje - data_pub).days <= JANELA_MAXIMA_DIAS
