# Gera cego/<banca>/lote-NNN.json (sem gabarito) a partir de trabalho/<banca>/lote-NNN.json.
# Uso: python -I -X utf8 cegar.py <raiz do acervo> <banca> [lote-NNN ...]
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _comum import ler, pasta

raiz, banca, nomes = sys.argv[1], sys.argv[2], sys.argv[3:]
t, c = pasta(raiz, 'trabalho', banca), pasta(raiz, 'cego', banca)
c.mkdir(parents=True, exist_ok=True)
for f in ([t / f'{n}.json' for n in nomes] or sorted(t.glob('lote-*.json'))):
    lote = ler(f)
    for q in lote['questoes']:
        q.pop('gabaritoOficial', None)
        q.pop('ocorrencias', None)
    lote.pop('provas', None)
    (c / f.name).write_text(json.dumps(lote, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'{f.name}: {len(lote["questoes"])} questões sem gabarito')
