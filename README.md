# fuseaprova-acervo

Dados do plano de expansão nacional. Regras e formato: `docs/PLANO-EXPANSAO.md` no repositório fuseaprova.

- `bancas.json`: mapa das bancas
- `fontes.json`: fontes do radar (páginas de inscrições abertas do PCI e das bancas). Cada item tem `id`, `tipo` (agregador ou banca), `nome`, `url`, `o_que_tem`, `banca` ou `regiao` quando cabe, `formato`, `verificado`, `robots_permite` e `observacoes`. Página com `verificado: false` ainda não foi lida por ninguém.
- `catalogo/<banca>.json`: certames
- `FILA.json`: estado de cada caderno
- `trabalho/<banca>/lote-NNN.json`: questões extraídas pelo coletor (ver `coletor/LEIA-ME.md`)
- `lotes/<banca>/lote-NNN.json`: questões resolvidas
- `coletor/`: coletor Python que roda no Actions (`.github/workflows/coleta.yml`)
- `CUSTO.md`: lotes por semana
- `PARA-O-DONO.md`: decisões pendentes
