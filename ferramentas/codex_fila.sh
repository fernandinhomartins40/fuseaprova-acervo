#!/usr/bin/env bash
# Fila do Codex: resolve as seleções na ordem dos concursos que vendem primeiro. Pode ser rodada de novo: retoma de onde parou.
cd "$(dirname "$0")/.." || exit 1
for x in "furb-agregadores furb" "vargem fepese" "banca-univali univali" "banca-univida univida" "banca-access access" "banca-ameosc ameosc" \
  "banca-gama gama" "banca-educa-pb educa-pb" "banca-legalle legalle" "banca-fundatec fundatec" "banca-consesp consesp" "banca-aocp aocp"; do
  set -- $x
  python -I -X utf8 ferramentas/codex_lotes.py "selecoes/$1" "$2" || { echo "parou em $1"; exit 1; }
done
