# Boletim Focus — briefing do projeto

## Objetivo
Toda segunda-feira, baixar o Boletim Focus mais recente do Banco Central do
Brasil (PDF), extrair o texto e preparar um resumo executivo. Depois de gerar
o resumo, enviá-lo por e-mail ao destinatário configurado na Routine.

Cada boletim leva no nome a data da **sexta-feira** em que a coleta termina
(ex.: `R20261211.pdf`), mas o BCB só o **publica na segunda seguinte**
(o de 11/12/2026 saiu em 14/12/2026). Antes disso, a URL responde 401.

## Automação
- GitHub Action: segunda e terça às 9h15, 11h15 e 14h15 (Brasília). Os
  horários agendados do GitHub podem atrasar, e o BCB pode liberar tarde; a
  terça cobre semanas com feriado na segunda. Cada execução só faz commit se
  houver arquivo novo.
- Routine: dispara quando um `data/focus_*.txt` novo chega à `main` (o commit
  do Action). Tem também um horário de segurança (segunda e terça, 16h), que
  só envia se o resumo do boletim mais recente ainda não existir em
  `output/focus/`.

## Fonte
- Página de publicações: https://www.bcb.gov.br/publicacoes/focus
- Padrão de URL do PDF: `https://www.bcb.gov.br/content/focus/focus/R{AAAAMMDD}.pdf`
  (ex.: `R20261204.pdf` para a publicação de 04/12/2026)

## Estrutura
- `src/` — código Python (download e extração de texto)
- `tests/` — testes
- `data/` — PDFs e textos extraídos baixados, e a planilha de feriados
- `output/focus/` — resumos executivos em HTML
- `.github/workflows/` — download semanal (GitHub Actions)
- `routine-prompt.md` — roteiro da Routine que escreve o resumo e envia o e-mail

## Convenções
- Arquivos nomeados `focus_AAAA-MM-DD`, usando a **data do boletim** (a do
  nome do PDF no BCB, ou seja, a sexta de referência)
  (ex.: `data/focus_2026-12-04.pdf`, `data/focus_2026-12-04.txt`,
  `output/focus/focus_2026-12-04.html`).
- `data/` guarda os PDFs e textos baixados.
- `output/focus/` guarda os resumos em HTML.

## Regras
- **Nunca inventar número.** Toda mediana citada no resumo deve ser exatamente
  a que consta no PDF daquela semana. Se um valor não puder ser extraído,
  dizer isso explicitamente em vez de estimar.
- **Data de partida:** o download parte da sexta-feira mais recente (contando
  o próprio dia, se hoje for sexta). Se o PDF não existir (HTTP 404), recua um
  dia útil por vez, até 7 tentativas.
- **Feriados:** a lista de feriados nacionais está em
  `data/feriados_nacionais.xlsx` (aba `Feriados`, colunas `Data`, `Dia da Semana`,
  `Feriado`; cobertura 2001–2099). Fins de semana e feriados são pulados no
  recuo. Quando a sexta é feriado, o boletim leva a data do dia útil anterior
  (ex.: 19/11/2026, quinta, porque 20/11 é feriado), e o recuo chega nele.
- **Falhas de acesso:** 404 (não existe) e 401 (acesso negado; em geral,
  boletim ainda não liberado) fazem o download recuar. Se houve 401 antes de achar o PDF, o script grava
  `data/focus_AAAA-MM-DD.revisar` explicando quais boletins foram bloqueados,
  e o resumo sai com `[REVISAR]` no assunto. Qualquer outra resposta (403,
  5xx, conteúdo que não é PDF, erro de rede) interrompe com erro.
- **Relatório na segunda:** o resumo sai na segunda-feira, assim que o BCB
  libera o boletim com data da sexta anterior (ou da quinta, se a sexta foi
  feriado).
- **Um e-mail por boletim:** se `output/focus/focus_AAAA-MM-DD.html` do
  boletim mais recente já existe em `main`, o resumo já foi enviado; a
  Routine não envia de novo.
- **E-mail:** o envio acontece só depois que o resumo executivo foi gerado e
  salvo em `output/focus/`. O endereço do destinatário fica na configuração
  da Routine, nunca em arquivos do repositório (que é público).
