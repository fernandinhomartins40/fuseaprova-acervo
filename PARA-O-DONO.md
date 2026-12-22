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

## 2026-12-13 — Push na main do fuseaprova faz deploy
O `deploy.yml` roda o deploy completo em todo push na main, até quando só muda um `.md`. Por isso, a partir de agora o código do fuseaprova vai só por PR, e você decide quando entra (o merge é o deploy). As marcações da fila também vão no PR. Se quiser que um push só de docs não faça deploy, dá para pôr `paths-ignore: ['docs/**', '**/*.md']` no `push` do `deploy.yml` (não mexi: workflows são seus). Também vi o deploy de f932177 falhar no passo "Preparar SSH", antes de chegar na VPS; a produção não foi tocada.

## 2026-12-13 — Um PR por etapa
O `PROMPT-DUET-PUBLICACAO.md` pede um PR por etapa. A etapa 1 é o PR #2 (branch `claude/project-thread-vjc8kw`). A etapa 2 vai num PR empilhado (branch `claude/project-thread-vjc8kw-etapa2`, com base no da etapa 1). Faça o merge na ordem: primeiro o #2, depois o da etapa 2.

## 2026-12-13 — Etapa 2 (PR #3): conferir a banca das provas antes do merge
O PR #3 faz cada concurso ver só as questões das suas bancas. Palmital continua vendo tudo que começa com "FAU" no nome da banca. Antes do merge, rode em produção `select banca, status, count(*) from provas_origem group by 1, 2;`: se alguma prova de Palmital tiver banca com outra grafia, ela sumiria para o aluno e precisa entrar na lista do edital antes. Merge do #2 primeiro, depois o #3.

## 2026-12-13 — Etapa 3 (PR #4) e etapa 4 da publicação
A etapa 3 está no PR #4 (empilhado no #3): o acesso pago passa a ser conferido no concurso ativo. Antes do merge, a consulta da descrição do PR tem de dar 0 em produção. Ordem dos merges: #2, #3, #4.
A etapa 4 (publicar as questões) não é minha: ela pede o workflow `aplicar.yml` com o Environment `producao`, a chave da VPS como secret e um ensaio com dump da produção. Workflows, VPS e dumps ficam com você. Quando quiser, eu escrevo o roteiro do workflow num `.md` para você revisar e criar.

## 2026-12-13 — Radar de concursos (PR #5)
A frente 3 inteira está no PR #5 do fuseaprova (empilhado no #4): tabelas, job semanal, rotas e a tela `/super/radar`. Ordem dos merges: #2, #3, #4 e #5. Antes do merge, o worker precisa do mesmo `SESSION_SECRET` da API no `.env`; sem chave da IA o radar só lista os títulos. Parei a sessão aqui porque o dia chegou a US$ 68 estimados e o próximo item (frente 5) passaria do limite de US$ 70.

## 2026-12-13 — Sonda das bancas e JC Concursos (Claude Code, PC do dono)
Sonda de 36 sites com o próprio coletor (resultado em bancas.json, campo motivo_bloqueio):
- **Bloqueiam robô** (captcha, 403 ou robots.txt): Legalle, FEPESE, La Salle, Fafipa, AMAUC, IBFC, Consesp, Fundep, Fumarc, Vunesp, Fadesp. A Objetiva bloqueia no Actions (Cloudflare).
- **Avança SP:** as páginas têm a PROVA e o GABARITO DEFINITIVO, mas os PDFs ficam num CDN com robots "Disallow: /". Por isso fica fora.
- **Restantes:** os sites montam a página com JavaScript ou não mostram a prova na página do certame. Cada um precisa de adaptador próprio.
- **Melhor fonte achada: JC Concursos** (jcconcursos.com.br/provas/por-organizadora). Robots liberado, sem captcha, com caderno e gabarito oficial em cerca de 200 organizadoras. Adaptador pronto: `coletor/bancas/jcconcursos.py`, com testes.
  - **DECISÃO DO DONO:** o gabarito do JC é o PDF oficial da banca, mas quase nunca diz "definitivo". Para usar o JC, é preciso aceitar esse gabarito (`coleta.aceitar_gabarito_oficial: true` em bancas.json). Assim, o Resolvedor confere às cegas, e o que divergir vai para revisão.
  - **Para o Duet:** o primeiro teste (FEPESE, Câmara de Palhoça) baixou caderno e gabarito, mas o pareamento falhou. O caderno de nível superior serve aos cargos S1 a S4, e o gabarito tem um bloco por código ("S1 Direito", "S2 Contador"...). O `gabarito.py` não leu os nomes dos blocos ("sem nome"). Também é preciso descobrir pelo texto do caderno quais códigos ele cobre. Esse é o próximo trabalho do coletor: um leitor de gabarito por formato de banca, começando pelos formatos de Vunesp, FCC e FEPESE.
- **SEGURANÇA, corrigido:** o `pacote.py` não gravava a banca das provas. O `conteudo:aplicar` trata prova sem banca como FAU, ativa e visível em Palmital. Agora a banca vai da fila (`bancaNome`) até o pacote, e o pacote se recusa a sair sem banca ou com uma banca que não é a FAU usando o nome FAU. Há testes em `coletor/testes/test_jcconcursos.py`.

## 2026-12-13 — fgv:dataprev26:analista-de-processamento:lista-de-processamento-cns013-tipo-1-pdf: definitivo contradiz o preliminar
No caderno https://conhecimento.fgv.br/sites/default/files/concursos/analista-de-processamento-cns013-tipo-1.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 4, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-13 — fgv:prefeiturademacae26:cirurgiao-dentista-pacientes-com-necessidades-especiais:necessidades-especiais-cns103-tipo-1-pdf: definitivo contradiz o preliminar
No caderno https://conhecimento.fgv.br/sites/default/files/concursos/cirurgiao-dentista-pacientes-com-necessidades-especiais-cns103-tipo-1.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 29, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-13 — fgv:cprm:pesquisador-em-geociencias-engenharia-ambiental:engenharia-ambiental-cns01e01-tipo-1-pdf: definitivo contradiz o preliminar
No caderno https://conhecimento.fgv.br/sites/default/files/concursos/pesquisador-em-geociencias-engenharia-ambiental-cns01e01-tipo-1.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 58, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-15 — Decisões do dono
- **Gabarito do JC Concursos e do Estude Grátis: ACEITO** (`aceitar_gabarito_oficial: true`). Entram como gabarito oficial. O Resolvedor (depois, pelo Duet) confere às cegas, e o que divergir vai para revisão.
- **Coleta pelo PC do dono: SIM**, para Cesgranrio, Selecon, Igeduc e Indepac (`so_local: true` em bancas.json). O Actions pula essas bancas. O PC roda `ferramentas/coletar-local.ps1` a cada 30 min pelo Agendador de Tarefas (`ferramentas/agendar-coleta-local.ps1`). O coletor segue respeitando robots.txt e o rate limit, e para se o site pedir captcha ou login também no PC.
- **Coleta no GitHub a cada 30 min.** Quando uma rodada traz coisa nova, a próxima já começa logo em seguida, até esvaziar a fila.
- **Duet:** fica para depois, para revisar o que for coletado. Ninguém resolve com IA por enquanto.

## 2026-12-15 — cesgranrio:portal-19:prova-1-arquiteto:ayochxqnmjjno23c5mcmwbj-2bcl6wrsjtxoi-3d: definitivo contradiz o preliminar
No caderno https://concursos.cesgranrio.org.br/media/gpoweb-prd-hibrido3/eventos/19/conteudos/f996fb6c-5b19-42b4-ac76-2f8814ab31ce.pdf?sv=2025-01-05&se=2036-12-12T03%3A34%3A26Z&sr=c&sp=r&sig=f9IWWt2uaYOcHXqNMjjNo23C5MCMwbJ%2BCl6wrsJTXoI%3D, o gabarito definitivo traz outra letra que o preliminar nas questões 31, 32, 34, 35, 36, 37, 38, 39, 40, 41, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-15 — cesgranrio:portal-19:prova-1-arquiteto:ayochxqnmjjno23c5mcmwbj-2bcl6wrsjtxoi-3d: definitivo contradiz o preliminar
No caderno https://concursos.cesgranrio.org.br/media/gpoweb-prd-hibrido3/eventos/19/conteudos/f996fb6c-5b19-42b4-ac76-2f8814ab31ce.pdf?sv=2025-01-05&se=2036-12-12T03%3A34%3A26Z&sr=c&sp=r&sig=f9IWWt2uaYOcHXqNMjjNo23C5MCMwbJ%2BCl6wrsJTXoI%3D, o gabarito definitivo traz outra letra que o preliminar nas questões 31, 32, 34, 35, 36, 37, 38, 39, 40, 41, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-15 — selecon:selecon-mt-89:processo-seletivo-01-2026-prefeitura-municipal-de-conquista-d-oeste-mt:577cf9da-4017-4507-8563-384925ee9b9b-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/779/concursos/89/anexos/577cf9da-4017-4507-8563-384925ee9b9b.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 24, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-15 — cesgranrio:portal-19:prova-1-arquiteto:ayochxqnmjjno23c5mcmwbj-2bcl6wrsjtxoi-3d: definitivo contradiz o preliminar
No caderno https://concursos.cesgranrio.org.br/media/gpoweb-prd-hibrido3/eventos/19/conteudos/f996fb6c-5b19-42b4-ac76-2f8814ab31ce.pdf?sv=2025-01-05&se=2036-12-12T03%3A34%3A26Z&sr=c&sp=r&sig=f9IWWt2uaYOcHXqNMjjNo23C5MCMwbJ%2BCl6wrsJTXoI%3D, o gabarito definitivo traz outra letra que o preliminar nas questões 31, 32, 34, 35, 36, 37, 38, 39, 40, 41, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-15 — selecon:selecon-mt-89:processo-seletivo-01-2026-prefeitura-municipal-de-conquista-d-oeste-mt:577cf9da-4017-4507-8563-384925ee9b9b-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/779/concursos/89/anexos/577cf9da-4017-4507-8563-384925ee9b9b.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 24, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-15 — cesgranrio:portal-19:prova-1-arquiteto:ayochxqnmjjno23c5mcmwbj-2bcl6wrsjtxoi-3d: definitivo contradiz o preliminar
No caderno https://concursos.cesgranrio.org.br/media/gpoweb-prd-hibrido3/eventos/19/conteudos/f996fb6c-5b19-42b4-ac76-2f8814ab31ce.pdf?sv=2025-01-05&se=2036-12-12T03%3A34%3A26Z&sr=c&sp=r&sig=f9IWWt2uaYOcHXqNMjjNo23C5MCMwbJ%2BCl6wrsJTXoI%3D, o gabarito definitivo traz outra letra que o preliminar nas questões 31, 32, 34, 35, 36, 37, 38, 39, 40, 41, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-15 — selecon:selecon-mt-89:processo-seletivo-01-2026-prefeitura-municipal-de-conquista-d-oeste-mt:577cf9da-4017-4507-8563-384925ee9b9b-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/779/concursos/89/anexos/577cf9da-4017-4507-8563-384925ee9b9b.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 24, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-15 — copeve-ufal:copeve-528:engenheiro-eletricista:ova-07-engenheiro-eletricista-tipo-1-pdf: definitivo contradiz o preliminar
No caderno https://copeve.ufal.br/sistema/anexos/Tecnico-Administrativo UFAL Efetivo - Edital n.021-2023 - Medio e Superior/PROVA - 07. ENGENHEIRO ELETRICISTA - TIPO 1.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 50, 58, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-15 — copeve-ufal:copeve-528:medico-clinica-medica:rova-10-medico-clinica-medica-tipo-1-pdf: definitivo contradiz o preliminar
No caderno https://copeve.ufal.br/sistema/anexos/Tecnico-Administrativo UFAL Efetivo - Edital n.021-2023 - Medio e Superior/PROVA - 10. MEDICO CLINICA MEDICA - TIPO 1.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 36, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2560:analista-de-controle-interno:nalista-de-controle-interno-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2560/anexos/60252f62-cd78-4839-b024-536e8be901cd.zip#CADERNOS DE PROVA ANALISTA DE CONTROLE INTERNO/31731-ANALISTA-DE-CONTROLE-INTERNO-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 5, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2559:professor-de-historia:31774-professor-de-historia-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2559/anexos/02e3765e-b4e9-4809-aaa4-98c02a2ce719.zip#CADERNOS DE PROVA PROFESSOR DE HISTÓRIA/31774-PROFESSOR-DE-HISTORIA-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 8, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2555:professor-ensino-fundamental-series-iniciais:fundamental-series-iniciais-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2555/anexos/81b86a36-5390-4bdb-ba01-17969f3ab02f.zip#31169-PROFESSOR-ENSINO-FUNDAMENTAL-SERIES-INICIAIS-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 14, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2555:professor-de-educacao-infantil-creche:de-educacao-infantil-creche-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2555/anexos/83926d09-dc77-47a9-96b0-a106989d8515.zip#31167-PROFESSOR-DE-EDUCACAO-INFANTIL-(CRECHE)-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 14, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2554:fiscal-de-obras-e-posturas:-fiscal-de-obras-e-posturas-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2554/anexos/7a1b9960-14df-48ab-9109-dff8fa6134c2.zip#31176-FISCAL-DE-OBRAS-E-POSTURAS-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 11, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2545:enfermeiro-a:15ec-zip-30706-enfermeiro-a-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2545/anexos/5e078f96-2b10-423c-9fa9-d64b8aaa15ec.zip#30706-ENFERMEIRO(A)-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 2, 3, 5, 9, 10, 12, 13, 14, 16, 17, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2529:enfermeiro:7468ec-zip-30158-enfermeiro-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2529/anexos/b3c21b3d-0830-4d47-bbf4-6a2fbd7468ec.zip#30158-ENFERMEIRO-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 25, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2528:operador-de-maquina-cnh-categoria-c-d-ou-e:uina-cnh-categoria-c-d-ou-e-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2528/anexos/1295327e-529b-46b0-a9d4-ea3faca1a1e9.zip#30103-OPERADOR-DE-MAQUINA-(CNH-CATEGORIA-C-D-OU-E)-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 22, 25, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2528:tecnico-administrativo:0106-tecnico-administrativo-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2528/anexos/25006cec-7b7a-408e-b5ed-0ae00b8e3108.zip#30106-TECNICO-ADMINISTRATIVO-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 21, 28, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2528:tecnico-em-enfermagem:30107-tecnico-em-enfermagem-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2528/anexos/f778525e-8866-4f37-883e-db4e8006432f.zip#30107-TECNICO-EM-ENFERMAGEM-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 22, 26, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2527:professor-de-anos-iniciais-do-ensino-fundamental-habilitado:sino-fundamental-habilitado-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2527/anexos/f5c051fc-faea-4a7c-a8fb-d8524148f139.zip#30053-PROFESSOR-DE-ANOS-INICIAIS-DO-ENSINO-FUNDAMENTAL-(HABILITADO-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 11, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2524:procurador-municipal:29823-procurador-municipal-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2524/anexos/b761e20f-89c7-4a32-b122-377c1bdb7f8d.zip#Procurador Municipal/29823-PROCURADOR-MUNICIPAL-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 20, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2514:secretario-executivo-1-matriz-compressed:etario-executivo-1-matriz-compressed-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2514/anexos/e59c0a44-bd9a-4f9c-9929-b80dceccc997.zip#Cadernos de Prova/Secretário-Executivo/29592-SECRETARIO-EXECUTIVO-1-MATRIZ_compressed.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 20, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2510:assistente-tecnico-pedagogico:sistente-tecnico-pedagogico-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2510/anexos/c820e971-25f0-41d2-9374-1e8214faff29.zip#Assistente Técnico-Pedagógico/29406-ASSISTENTE-TECNICO-PEDAGOGICO-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 28, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2510:agente-fiscal-de-tributos-e-obras:-fiscal-de-tributos-e-obras-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2510/anexos/159c5254-03fd-411f-926a-19ca534eaadc.zip#Agente Fiscal de Tributos e Obras/29407-AGENTE-FISCAL-DE-TRIBUTOS-E-OBRAS-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 28, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2560:analista-de-controle-interno:nalista-de-controle-interno-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2560/anexos/60252f62-cd78-4839-b024-536e8be901cd.zip#CADERNOS DE PROVA ANALISTA DE CONTROLE INTERNO/31731-ANALISTA-DE-CONTROLE-INTERNO-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 5, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2559:professor-de-historia:31774-professor-de-historia-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2559/anexos/02e3765e-b4e9-4809-aaa4-98c02a2ce719.zip#CADERNOS DE PROVA PROFESSOR DE HISTÓRIA/31774-PROFESSOR-DE-HISTORIA-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 8, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2555:professor-ensino-fundamental-series-iniciais:fundamental-series-iniciais-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2555/anexos/81b86a36-5390-4bdb-ba01-17969f3ab02f.zip#31169-PROFESSOR-ENSINO-FUNDAMENTAL-SERIES-INICIAIS-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 14, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2555:professor-de-educacao-infantil-creche:de-educacao-infantil-creche-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2555/anexos/83926d09-dc77-47a9-96b0-a106989d8515.zip#31167-PROFESSOR-DE-EDUCACAO-INFANTIL-(CRECHE)-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 14, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2554:fiscal-de-obras-e-posturas:-fiscal-de-obras-e-posturas-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2554/anexos/7a1b9960-14df-48ab-9109-dff8fa6134c2.zip#31176-FISCAL-DE-OBRAS-E-POSTURAS-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 11, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2545:enfermeiro-a:15ec-zip-30706-enfermeiro-a-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2545/anexos/5e078f96-2b10-423c-9fa9-d64b8aaa15ec.zip#30706-ENFERMEIRO(A)-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 2, 3, 5, 9, 10, 12, 13, 14, 16, 17, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2529:enfermeiro:7468ec-zip-30158-enfermeiro-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2529/anexos/b3c21b3d-0830-4d47-bbf4-6a2fbd7468ec.zip#30158-ENFERMEIRO-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 25, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2528:operador-de-maquina-cnh-categoria-c-d-ou-e:uina-cnh-categoria-c-d-ou-e-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2528/anexos/1295327e-529b-46b0-a9d4-ea3faca1a1e9.zip#30103-OPERADOR-DE-MAQUINA-(CNH-CATEGORIA-C-D-OU-E)-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 22, 25, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2528:tecnico-administrativo:0106-tecnico-administrativo-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2528/anexos/25006cec-7b7a-408e-b5ed-0ae00b8e3108.zip#30106-TECNICO-ADMINISTRATIVO-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 21, 28, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2528:tecnico-em-enfermagem:30107-tecnico-em-enfermagem-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2528/anexos/f778525e-8866-4f37-883e-db4e8006432f.zip#30107-TECNICO-EM-ENFERMAGEM-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 22, 26, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2527:professor-de-anos-iniciais-do-ensino-fundamental-habilitado:sino-fundamental-habilitado-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2527/anexos/f5c051fc-faea-4a7c-a8fb-d8524148f139.zip#30053-PROFESSOR-DE-ANOS-INICIAIS-DO-ENSINO-FUNDAMENTAL-(HABILITADO-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 11, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2524:procurador-municipal:29823-procurador-municipal-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2524/anexos/b761e20f-89c7-4a32-b122-377c1bdb7f8d.zip#Procurador Municipal/29823-PROCURADOR-MUNICIPAL-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 20, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2514:secretario-executivo-1-matriz-compressed:etario-executivo-1-matriz-compressed-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2514/anexos/e59c0a44-bd9a-4f9c-9929-b80dceccc997.zip#Cadernos de Prova/Secretário-Executivo/29592-SECRETARIO-EXECUTIVO-1-MATRIZ_compressed.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 20, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2510:assistente-tecnico-pedagogico:sistente-tecnico-pedagogico-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2510/anexos/c820e971-25f0-41d2-9374-1e8214faff29.zip#Assistente Técnico-Pedagógico/29406-ASSISTENTE-TECNICO-PEDAGOGICO-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 28, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — ameosc:ameosc-2510:agente-fiscal-de-tributos-e-obras:-fiscal-de-tributos-e-obras-1-matriz-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/98/concursos/2510/anexos/159c5254-03fd-411f-926a-19ca534eaadc.zip#Agente Fiscal de Tributos e Obras/29407-AGENTE-FISCAL-DE-TRIBUTOS-E-OBRAS-1-MATRIZ.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 28, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — gama:gama-43:contador:4c0c48dc-4331-40f2-b8d8-6cd4177d59ad-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/602/concursos/43/anexos/4c0c48dc-4331-40f2-b8d8-6cd4177d59ad.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 5, 20, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — gama:gama-43:procurador-juridico:c99d64b7-589b-4611-8d80-1e4ec3d56db4-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/602/concursos/43/anexos/c99d64b7-589b-4611-8d80-1e4ec3d56db4.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 5, 20, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — gama:gama-43:controlador-interno:4e204656-dfad-4787-9914-de210d69c302-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/602/concursos/43/anexos/4e204656-dfad-4787-9914-de210d69c302.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 5, 20, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — access:concursos-180:professor-ii:a7346565-bb56-428e-aa74-72c52142a7ca-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/422/concursos/180/anexos/a7346565-bb56-428e-aa74-72c52142a7ca.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 2, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — gama:gama-43:contador:4c0c48dc-4331-40f2-b8d8-6cd4177d59ad-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/602/concursos/43/anexos/4c0c48dc-4331-40f2-b8d8-6cd4177d59ad.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 5, 20, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — gama:gama-43:procurador-juridico:c99d64b7-589b-4611-8d80-1e4ec3d56db4-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/602/concursos/43/anexos/c99d64b7-589b-4611-8d80-1e4ec3d56db4.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 5, 20, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — gama:gama-43:controlador-interno:4e204656-dfad-4787-9914-de210d69c302-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/602/concursos/43/anexos/4e204656-dfad-4787-9914-de210d69c302.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 5, 20, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-16 — access:concursos-180:professor-ii:a7346565-bb56-428e-aa74-72c52142a7ca-pdf: definitivo contradiz o preliminar
No caderno https://anexos-r2.selecao.net.br/uploads/422/concursos/180/anexos/a7346565-bb56-428e-aa74-72c52142a7ca.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 2, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-21 — iades:iades-e351ccad:codigo-116-turno-matutino:20160321172439668-pdf: definitivo contradiz o preliminar
No caderno https://www.iades.com.br/inscricao/upload/141/20160321172439668.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 43, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-21 — iades:iades-e351ccad:codigo-117-turno-matutino:20160321172759526-pdf: definitivo contradiz o preliminar
No caderno https://www.iades.com.br/inscricao/upload/141/20160321172759526.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 42, sem marcar alteração e sem retificação publicada. O item ficou em revisao.

## 2026-12-22 — iades:iades-a29783ea:hfa-hospital-das-forcas-armadas-processo-seletivo-publico:201512141725579-pdf: definitivo contradiz o preliminar
No caderno https://www.iades.com.br/inscricao/upload/137/201512141725579.pdf, o gabarito definitivo traz outra letra que o preliminar nas questões 23, sem marcar alteração e sem retificação publicada. O item ficou em revisao.
