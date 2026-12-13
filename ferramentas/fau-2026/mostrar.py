# Mostra um lote CEGO (sem gabarito) em texto compacto, para resolver antes de conferir.
# Uso: python -I -X utf8 mostrar.py <pasta importacao> <lote-NNN>
import json, pathlib, sys

w = pathlib.Path(sys.argv[1])
lote = json.loads((w / 'cego' / f'{sys.argv[2]}.json').read_text(encoding='utf-8'))
apoios = {}
for q in lote['questoes']:
    cab = f"#{q['numero']} [{q['disciplina']}"
    if q['disciplina'] == 'especificos':
        cab += f" | {','.join(q['areasDasProvas'])}"
    cargos = q['cargos']
    cab += f"] {'; '.join(cargos[:4])}{' +' + str(len(cargos) - 4) if len(cargos) > 4 else ''}"
    if q['anulada']:
        cab += ' (ANULADA)'
    if q['avisos']:
        cab += ' !! ' + ' | '.join(a for a in q['avisos'] if 'texto de apoio' not in a and 'gabarito alterado' not in a)
    print(cab)
    a = q['textoApoio']
    if a:
        if a in apoios:
            print(f"APOIO: o mesmo do #{apoios[a]}")
        else:
            apoios[a] = q['numero']
            print('APOIO:', a)
    print(q['enunciado'])
    for alt in q['alternativas']:
        print(f"{alt['letra']}) {alt['texto']}")
    print()
