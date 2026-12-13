# Confere lotes enriquecidos: campos válidos, uma entrada por questão e a resposta própria contra o
# gabarito DEFINITIVO. Mostra as divergências para a segunda leitura. Sai com 1 se houver erro.
# Uso: python -I -X utf8 conferir.py <raiz do acervo> <banca> <lote-NNN> [...]
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _comum import AREAS, ler, pasta, assuntos_prod

raiz, banca = sys.argv[1], sys.argv[2]

assuntos = assuntos_prod(raiz, banca)
chaves = set(assuntos)
discs = {d for d, _ in chaves}
total_erros = 0
for nome in sys.argv[3:]:
    t = ler(pasta(raiz, 'trabalho', banca) / f'{nome}.json')
    e = ler(pasta(raiz, 'enriquecido', banca) / f'{nome}.json')
    por_n = {q['n']: q for q in e['questoes']}
    erros, diverge = [], []
    if len(por_n) != len(e['questoes']):
        erros.append('número repetido')
    for q in t['questoes']:
        x = por_n.get(q['numero'])
        ref = f"#{q['numero']}"
        if not x:
            erros.append(f'{ref}: falta'); continue
        if x.get('d') not in discs: erros.append(f'{ref}: disciplina {x.get("d")}')
        if (x.get('d'), x.get('a')) not in chaves: erros.append(f"{ref}: assunto {x.get('d')}:{x.get('a')} desconhecido")
        ar = x.get('ar', [])
        if any(a not in AREAS for a in ar): erros.append(f'{ref}: área inválida {ar}')
        if x.get('d') == 'especificos' and not ar: erros.append(f'{ref}: específica sem área')
        if x.get('d') != 'especificos' and ar: erros.append(f'{ref}: comum com área')
        if x.get('f') not in (1, 2, 3): erros.append(f'{ref}: dificuldade')
        if q.get('anulada'):
            continue
        if not all(str(x.get(k) or '').strip() for k in ('di', 'ex', 'db')) and not (x.get('img') or x.get('des') or x.get('rev')):
            erros.append(f'{ref}: falta dica/explicação/dica de bolso')
        if x.get('r') not in list('ABCDE'): erros.append(f'{ref}: resposta própria {x.get("r")}')
        if x.get('r') != q['gabaritoOficial'] and not x.get('seg') and not x.get('rev'):
            diverge.append((q, x))
    total_erros += len(erros)
    print(f"{nome}: {len(t['questoes'])} questões, {len(erros)} erros, {len(diverge)} divergências")
    for er in erros:
        print('  ERRO', er)
    for q, x in diverge:
        print(f"\n  DIVERGE #{q['numero']}: minha {x.get('r')} x oficial {q['gabaritoOficial']} ({x.get('a')})")
        if q.get('textoApoio'):
            print('   APOIO:', q['textoApoio'][:600])
        print('  ', q['enunciado'])
        for a in q['alternativas']:
            print(f"   {a['letra']}) {a['texto']}")
sys.exit(1 if total_erros else 0)
