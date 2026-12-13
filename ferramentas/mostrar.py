# Mostra um lote CEGO (sem gabarito) em texto compacto, para resolver antes de conferir.
# Uso: python -I -X utf8 mostrar.py <raiz do acervo> <banca> <lote-NNN>
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _comum import ler, pasta

lote = ler(pasta(sys.argv[1], 'cego', sys.argv[2]) / f'{sys.argv[3]}.json')
apoios = {}
for q in lote['questoes']:
    cab = f"#{q['numero']}"
    if q.get('cargos'):
        cab += ' ' + '; '.join(q['cargos'][:4])
    if q.get('anulada'):
        cab += ' (ANULADA)'
    if q.get('avisos'):
        cab += ' !! ' + ' | '.join(a for a in q['avisos'] if 'texto de apoio' not in a and 'gabarito alterado' not in a)
    print(cab)
    a = q.get('textoApoio')
    if a:
        if a in apoios:
            print(f'APOIO: o mesmo do #{apoios[a]}')
        else:
            apoios[a] = q['numero']
            print('APOIO:', a)
    for f in q.get('figuras') or []:
        print('FIGURA:', f)  # PNG recortado pelo coletor, relativo à raiz do acervo
    print(q['enunciado'])
    for alt in q['alternativas']:
        print(f"{alt['letra']}) {alt['texto']}")
    print()
