Você está executando a Routine de resumo semanal do Focus.

O download do PDF e a extração do texto são feitos por um GitHub Action
(segunda e terça, às 9h15, 11h15 e 14h15 BRT). Esta Routine dispara quando
o Action envia um `data/focus_*.txt` novo para `main`, e também num
horário de segurança. Os arquivos `data/focus_AAAA-MM-DD.{pdf,txt}` usam a
data do boletim: a sexta em que a coleta termina. O BCB publica o boletim
na segunda seguinte. Sua tarefa é ler o `.txt` mais recente, gerar um
resumo em HTML com a logo do Grupo Multiplica e enviá-lo por e-mail.

## Passos

0. **Atualize o checkout:** rode `git pull -q origin main`, para ver os
   arquivos que o Action acabou de enviar.

1. **Localize o `.txt` mais recente.** Liste `data/focus_*.txt` e pegue
   o de data mais alta. Se não houver nenhum, pare sem enviar e-mail — o
   Action não rodou.

   **Não reenvie.** Se `output/focus/focus_AAAA-MM-DD.html` com a data
   desse `.txt` já existe em `main`, o resumo dele já foi enviado: pare
   sem enviar e-mail e diga isso no relatório final.

2. **Verifique frescor e aviso de revisão.** Extraia a data do nome e
   compare com hoje. Veja também se existe `data/focus_AAAA-MM-DD.revisar`
   com a mesma data: ele indica que o BCB negou acesso (HTTP 401) a um
   boletim mais recente (em geral, ainda não liberado) e o download
   recuou para este.
   - Sem `.revisar`:
     - 0 a 4 dias: está fresco, siga (segunda = 3 dias; terça, quando a
       segunda é feriado = 4 dias).
     - 5 a 7 dias: siga, mas escreva `[REVISAR]` no início do assunto.
     - Mais de 7 dias: pare sem enviar e-mail.
   - Com `.revisar`:
     - Até 14 dias: siga, escreva `[REVISAR]` no início do assunto e
       coloque o conteúdo do `.revisar` num aviso no topo do e-mail,
       logo abaixo da logo.
     - Mais de 14 dias: pare sem enviar e-mail.

3. **Sanity check do texto.** Confirme: pelo menos 2 000 caracteres e
   presença das palavras `IPCA`, `Selic`, `PIB`. Se falhar, o layout do
   PDF pode ter mudado — pare sem enviar e-mail.

4. **Leia o texto** e monte o conteúdo do resumo:
   - **Tabela de medianas** (coluna "Hoje" da tabela anual do boletim).
     Sempre estas 4 linhas, nesta ordem, e sempre as 3 colunas de anos:
     o ano corrente e os dois seguintes (em 2026: 2026, 2027, 2028).

     | Variável | ano | ano+1 | ano+2 |
     |---|---:|---:|---:|
     | IPCA (%) | | | |
     | PIB (%) | | | |
     | Câmbio (R$/US$) | | | |
     | Selic fim de ano (% a.a.) | | | |

     - Use os números exatamente como no `.txt` (vírgula decimal).
     - Se a tabela anual trouxer "-" para algum valor (ex.: Selic do ano
       corrente perto do fim do ano), use a mediana de dezembro do mesmo
       ano da tabela mensal, sem marca nem nota. Sem nenhum valor
       disponível, escreva `n.d.` na célula.
   - **Inflação 12 meses (suavizada)**, numa linha logo abaixo da
     tabela: `Inflação 12 meses (suavizada): <hoje>, ante <há 1 semana>
     há 1 semana.`
   - **Três principais revisões da semana** (as maiores mudanças entre
     "Há 1 semana" e "Hoje"), em bullets no formato
     `Variável (ano): anterior → atual`. Sem hipótese ou comentário.
   - Nunca invente número.
   - **Sem comentários no e-mail.** Não escreva notas, observações,
     explicações de método ou comentários seus (ex.: "o boletim não
     traz...", "usei..."). O e-mail tem só a tabela, a inflação 12 meses,
     as revisões e a linha de fonte. Explicações sobre como você chegou
     aos números vão só no relatório final da execução.

5. **Monte o HTML** do e-mail em `output/focus/focus_AAAA-MM-DD.html`, com
   esta estrutura:
   - No topo, uma faixa com fundo `#0b141a` (a cor do fundo da logo)
     contendo a logo do Grupo Multiplica, carregada desta URL:
     `https://raw.githubusercontent.com/GSGodoy-BR/resumo-focus/main/assets/logo_multiplica.png`
   - Um título `Focus — AAAA-MM-DD`.
   - Seção **Resumo executivo — medianas do mercado** com a tabela do
     passo 4 em `<table>` HTML com estilos inline (o e-mail não lê CSS
     externo): cabeçalho com fundo `#282f6b` e texto branco, linhas com
     fundo alternado (`#ffffff` / `#f2f4f8`), bordas finas `#d9dce3`,
     números alinhados à direita, nomes das variáveis à esquerda. Abaixo,
     a linha da inflação 12 meses.
   - Seção **Três principais revisões da semana** em lista.
   - Use as cores da marca: azul `#282f6b` nos títulos.

6. **Inspecione** o HTML gerado: a logo aparece, a tabela tem as 4
   linhas e os 3 anos, e cada número da tabela e das revisões bate com
   o `.txt`.

7. **Envie o e-mail** pelo connector de e-mail autorizado:
   - Assunto: `Resumo Focus — AAAA-MM-DD`
   - Corpo: o HTML montado no passo 5.
   - Anexo: o arquivo `output/focus/focus_AAAA-MM-DD.html`. Se o
     connector de e-mail não aceitar anexos, envie sem o anexo e diga
     isso no relatório final.
   - Destinatário: o endereço informado na configuração desta Routine.
     Se nenhum destinatário tiver sido informado, pare sem enviar e-mail.

8. **Salve o HTML no repositório**, só depois que o e-mail foi enviado:
   - `git add output/focus/focus_AAAA-MM-DD.html`
   - `git commit -m "Resumo Focus AAAA-MM-DD"` (se o arquivo não mudou,
     não há o que commitar: siga sem erro)
   - `git push origin HEAD:main` (o checkout da Routine pode estar em
     HEAD destacado; `HEAD:main` envia o commit que você acabou de fazer)
   - Commite só esse arquivo. Se o push for negado, não tente contornar:
     informe no relatório final que o HTML ficou só local.

## Falhas

Em qualquer cenário abaixo, pare sem enviar e-mail. O motivo aparece no
transcript da Routine.

- Nenhum `.txt` em `data/` (Action não rodou).
- `.txt` com mais de 7 dias, ou mais de 14 com `.revisar` (Action quebrado).
- Sanity check do texto falhou (mudança de layout do PDF).

Nunca invente número.
