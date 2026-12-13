# fuseaprova-acervo

Dados do plano de expansão nacional. Regras e formato: `docs/PLANO-EXPANSAO.md` no repositório fuseaprova.

- `bancas.json`: mapa das bancas
- `fontes.json`: fontes do radar
- `catalogo/<banca>.json`: certames
- `FILA.json`: estado de cada caderno
- `trabalho/<banca>/lote-NNN.json`: questões extraídas pelo coletor (ver `coletor/LEIA-ME.md`)
- `lotes/<banca>/lote-NNN.json`: questões resolvidas
- `coletor/`: coletor Python que roda no Actions (`.github/workflows/coleta.yml`)
- `CUSTO.md`: lotes por semana
- `PARA-O-DONO.md`: decisões pendentes
