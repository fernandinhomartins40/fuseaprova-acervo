# Para o dono decidir


## 2026-12-13 — bancas.json sem verificação
O sandbox do agente Programador bloqueia (HTTP 403 do proxy) os sites das bancas (cebraspe, fgv, ibade, fau etc.). Por isso `bancas.json` foi escrito de memória: `url_encerrados`, `captcha_ou_login` e `robots_permite` estão `null` e `verificado:false`. Decisão: liberar os domínios das bancas na política de rede do ambiente da rotina, ou rodar a verificação (robots.txt) num workflow do GitHub Actions. Também confirmar com advogado FGV/Cebraspe/Cesgranrio (prioridade 3).

## 2026-12-13 — assuntos-prod.tsv — RESOLVIDO (12/12): 257 assuntos exportados da produção para assuntos-prod.tsv (disciplina|slug|nome)
O Resolvedor precisa de `assuntos-prod.tsv` (disciplina|slug|nome) exportado da produção. O agente não acessa a VPS. Gere com uma consulta a assuntos e coloque na raiz deste repositório (ou crie um workflow acervo-assuntos.yml no repo público).
