# Boletim Focus — pipeline semanal

Pipeline que baixa o [Boletim Focus](https://www.bcb.gov.br/publicacoes/focus)
do Banco Central do Brasil, extrai o texto do PDF e, numa automação agendada,
gera um resumo executivo e o envia por e-mail.

## Quem faz o quê

| Etapa | Feito por |
|---|---|
| Baixar o PDF do site do BCB | `src/baixar_focus.py` |
| Extrair o texto do PDF | `src/extrair_texto.py` |
| Escrever o resumo executivo | **um agente de IA**, lendo o `.txt` extraído |
| Enviar o resumo por e-mail | a automação agendada, depois do resumo pronto |

Os scripts Python **só baixam e extraem**. Eles não interpretam os números nem
escrevem o resumo. O resumo é escrito por um agente que lê o texto, seguindo as
regras do [CLAUDE.md](CLAUDE.md). A principal é: toda mediana citada tem de ser
exatamente a que está no PDF daquela semana.

## Estrutura

```
.
├── .github/workflows/
│   └── focus-download.yml   # download semanal automático (GitHub Actions)
├── assets/
│   └── logo_multiplica.png  # logo usada no cabeçalho do e-mail
├── data/
│   ├── feriados_nacionais.xlsx   # feriados nacionais (2001–2099)
│   ├── focus_AAAA-MM-DD.pdf      # PDFs baixados
│   └── focus_AAAA-MM-DD.txt      # textos extraídos
├── output/focus/            # resumos executivos em HTML (focus_AAAA-MM-DD.html)
├── src/
│   ├── baixar_focus.py      # baixa o PDF mais recente
│   └── extrair_texto.py     # extrai o texto do PDF para .txt
├── tests/
│   └── test_baixar_focus.py
├── CLAUDE.md                # briefing e regras para o agente
├── demo.py                  # roda download + extração em sequência
├── pytest.ini
├── requirements.txt
└── routine-prompt.md        # roteiro do agente que escreve o resumo e envia o e-mail
```

Os arquivos são nomeados pela **data do boletim**: `focus_AAAA-MM-DD`.

## Como o download escolhe a data

Cada boletim leva a data da sexta-feira em que a coleta termina
(ex.: `R20261211.pdf`), mas o BCB só o publica na segunda seguinte. Antes
disso, o endereço responde 401. O download:

1. Parte da sexta-feira mais recente (o próprio dia, se hoje for sexta).
2. Tenta `https://www.bcb.gov.br/content/focus/focus/R{AAAAMMDD}.pdf`. Se o
   BCB responder 404, recua um dia útil e tenta de novo, até 7 vezes.
3. Pula fins de semana e feriados (segundo `data/feriados_nacionais.xlsx`).
   Quando a sexta é feriado, o boletim leva a data do dia útil anterior, e o
   recuo chega nele.
4. Só aceita a resposta se ela for um PDF de verdade, ou seja, se começar com
   `%PDF`.
5. Se o BCB responder 401 (em geral, boletim ainda não liberado), também
   recua, mas grava
   `data/focus_AAAA-MM-DD.revisar` ao lado do PDF baixado. A Routine lê esse
   arquivo e envia o resumo com `[REVISAR]` no assunto. Qualquer outra falha
   (403, 5xx, erro de rede) interrompe o script com erro.

## Rodar localmente

Requer Python 3.10 ou mais recente.

```bash
python -m pip install -r requirements.txt
python demo.py            # baixa o PDF e extrai o texto para data/
python demo.py --abrir    # idem, e abre o .txt no navegador
```

As etapas também rodam separadas:

```bash
python src/baixar_focus.py
python src/extrair_texto.py                      # usa o PDF mais recente de data/
python src/extrair_texto.py --pdf data/focus_2026-12-04.pdf
```

## Testes

```bash
pytest -m "not network"   # só os testes offline (rápidos, sem internet)
pytest -m network         # só o teste que baixa o PDF de verdade
pytest                    # todos
```

O teste marcado com `network` depende do site do BCB. Ele pode falhar se o site
estiver fora do ar ou mudar o endereço, mesmo sem erro no código.

## Automação

O workflow [.github/workflows/focus-download.yml](.github/workflows/focus-download.yml)
roda segunda e terça às 9h15, 11h15 e 14h15 (horário de Brasília) e também
pode ser disparado manualmente na aba **Actions** do GitHub. Ele baixa o PDF,
extrai o texto e commita `data/focus_*.pdf` e `data/focus_*.txt` de volta ao
repositório. Os horários repetidos cobrem atrasos do agendador do GitHub e do
BCB, e a terça cobre semanas com feriado na segunda. Execuções sem arquivo
novo não fazem commit.

A Routine que escreve o resumo dispara quando um `data/focus_*.txt` novo chega
à `main`, ou seja, logo depois do commit do Action. Ela tem ainda um horário de
segurança (segunda e terça, 16h), que não reenvia um resumo já enviado.
