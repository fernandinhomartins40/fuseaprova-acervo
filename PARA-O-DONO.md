# Para o dono decidir


## 2026-12-13 — bancas.json sem verificação
O sandbox do agente Programador bloqueia (HTTP 403 do proxy) os sites das bancas (cebraspe, fgv, ibade, fau etc.). Por isso `bancas.json` foi escrito de memória: `url_encerrados`, `captcha_ou_login` e `robots_permite` estão `null` e `verificado:false`. Decisão: liberar os domínios das bancas na política de rede do ambiente da rotina, ou rodar a verificação (robots.txt) num workflow do GitHub Actions. Também confirmar com advogado FGV/Cebraspe/Cesgranrio (prioridade 3).

## 2026-12-13 — assuntos-prod.tsv — RESOLVIDO (12/12): 257 assuntos exportados da produção para assuntos-prod.tsv (disciplina|slug|nome)
O Resolvedor precisa de `assuntos-prod.tsv` (disciplina|slug|nome) exportado da produção. O agente não acessa a VPS. Gere com uma consulta a assuntos e coloque na raiz deste repositório (ou crie um workflow acervo-assuntos.yml no repo público).

## 2026-12-13 — Instituto Mais não publica cadernos
Lido em 13/12/2026: as páginas de certame do Instituto Mais (institutomais.org.br) só trazem editais, comunicados e o gabarito final e definitivo; não há caderno de questões nem aba de provas encerradas. O coletor cataloga os certames e os gabaritos, mas não gera itens na fila sem caderno. Para essas provas entrarem, os cadernos precisam vir de outra fonte pública (página do concurso no site da prefeitura ou câmara, ou diário oficial), etapa 5 da especificação. A conferência de 3 questões à mão contra o PDF fica pendente até existir um caderno: o ambiente desta sessão não acessa os sites das bancas.

## 2026-12-13 — Ligar cada banca no workflow de coleta
A coleta diária (coleta.yml) só roda bancas com verificado:true, e hoje todas estão false. Para ligar uma banca, rode o workflow à mão uma vez: Actions, Coleta de provas, Run workflow, com o slug no campo banca (comece por institutomais e pelas de onda 1: fundatec, objetivas, legalle, fepese, lasalle, ncufpr, fauel, fafipa, iobv). Se o site abrir, o coletor marca verificado:true sozinho e a banca entra na coleta diária; se bloquear, fica bloqueada com o motivo. Dois ajustes no workflow ficam para a sessão que cuida dele: incluir PARA-O-DONO.md no git add (por ora as notas do Actions vão para catalogo/_para-o-dono.md) e conferir que catalogo/_amostras/ pode ir para o Git (páginas públicas de exemplo, no máximo 3 por banca).

## 2026-12-13 — Fixtures reais das bancas
Os testes do coletor usam páginas sintéticas no formato observado, porque esta sessão não acessa os sites das bancas (o proxy do ambiente recusa). Na primeira execução no Actions, o coletor guarda até 3 páginas reais por banca em catalogo/_amostras/<banca>/ quando não acha certames ou PDFs; com elas dá para ajustar os adaptadores e criar fixtures reais.

## 2026-12-13 — Site da FAU no bancas.json
O `bancas.json` diz que a FAU é a "Fundação de Apoio Universitário", em www.fau.org.br. A FAU das provas do app é a FAU da Unicentro, e o coletor TS lê www.concursosfau.com.br. Não mudei o `bancas.json`; se você confirmar, troco o site e o nome. O `fontes.json` já usa concursosfau.com.br.

## 2026-12-13 — fontes.json com páginas não conferidas
As 13 páginas de inscrições abertas (PCI e as 6 bancas de prioridade 1) vieram de busca na web, porque o proxy desta sessão não abre esses sites. Todas estão com `verificado: false`. Elas precisam ser lidas uma vez (no Actions ou por você) antes de o radar usá-las.
