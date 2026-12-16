# Atalho do Resolvedor (junta cegar, reaproveitamento, conferir e pacote). Ver COMO-RESOLVER.md.
#   python -I -X utf8 lote.py novas  RAIZ BANCA NNN               gera o cego e mostra só as questões ainda não resolvidas
#   python -I -X utf8 lote.py fechar RAIZ BANCA NNN respostas.txt grava o enriquecido, confere e, sem erro, monta o pacote
# respostas.txt, uma linha por questão nova (sem "|" dentro dos textos):
#   n|r|disciplina|assunto|dificuldade|dica|explicação|dica de bolso|áreas (vírgula; só em especificos)|extras (JSON, opcional)
#   extras: {"seg":"C"}, {"rev":true,"obs":"..."}, {"img":true}, {"des":true}. Linha com # no começo é ignorada.
# Rodar `fechar` de novo com o arquivo corrigido refaz o lote.
import json, pathlib, subprocess, sys
AQUI = pathlib.Path(__file__).parent
sys.path.insert(0, str(AQUI))
from _comum import ler, pasta
from juntar_pacotes import norm

cmd, raiz, banca, nnn = sys.argv[1:5]
nome = f'lote-{nnn}'
rodar = lambda s, *a: subprocess.run([sys.executable, '-I', '-X', 'utf8', str(AQUI / s), raiz, banca, *a]).returncode
chave = lambda q: (norm(q['enunciado']), tuple(sorted(norm(a['texto']) for a in q['alternativas'])))


def resolvidas():
    """{chave: (texto da alternativa certa, resolução)} dos outros lotes já fechados."""
    m = {}
    for f in sorted(pasta(raiz, 'enriquecido', banca).glob('lote-*.json')):
        if f.stem == nome:
            continue
        e = {x['n']: x for x in ler(f)['questoes']}
        for q in ler(pasta(raiz, 'trabalho', banca) / f.name)['questoes']:
            x = e.get(q['numero'])
            if x and not x.get('img'):
                m[chave(q)] = (next(a['texto'] for a in q['alternativas'] if a['letra'] == (x.get('seg') or x['r'])), x)
    return m


if cmd == 'novas':
    if rodar('cegar.py', nome):
        sys.exit(1)
    m, textos, novas = resolvidas(), {}, 0
    for q in ler(pasta(raiz, 'cego', banca) / f'{nome}.json')['questoes']:
        if chave(q) in m:
            continue
        novas += 1
        print(f"\n## {q['numero']} [{'; '.join(q.get('cargos') or [])[:70]}]")
        t = q.get('textoApoio')
        if t:
            print('APOIO:', t if t not in textos else f'(o mesmo da questão {textos[t]})')
            textos.setdefault(t, q['numero'])
        for f in q.get('figuras') or []:
            print('FIGURA:', f)
        print(q['enunciado'])
        for a in q['alternativas']:
            print(f"{a['letra']}) {a['texto']}")
    print(f'\nNOVAS: {novas}')
elif cmd == 'fechar':
    novas = {}
    for i, l in enumerate(pathlib.Path(sys.argv[5]).read_text(encoding='utf-8').splitlines(), 1):
        if not l.strip() or l.startswith('#'):
            continue
        p = [c.strip() for c in l.split('|', 9)]
        if len(p) < 8:
            sys.exit(f'linha {i}: {len(p)} campos, são pelo menos 8')
        n, r, d, a, f, di, ex, db = p[:8]
        novas[int(n)] = {'n': int(n), 'r': r, 'd': d, 'a': a, 'ar': [x.strip() for x in (p[8] if len(p) > 8 else '').split(',') if x.strip()],
                         'f': int(f), 'di': di, 'ex': ex, 'db': db, **(json.loads(p[9]) if len(p) > 9 and p[9] else {})}
    m, saida = resolvidas(), []
    for q in ler(pasta(raiz, 'trabalho', banca) / f'{nome}.json')['questoes']:
        n = q['numero']
        if n in novas:
            saida.append(novas[n])
        elif chave(q) in m:
            certa, x = m[chave(q)]
            saida.append({**{k: v for k, v in x.items() if k != 'seg'}, 'n': n, 'r': next(a['letra'] for a in q['alternativas'] if norm(a['texto']) == norm(certa))})
        else:
            sys.exit(f'falta a questão {n}')
    e = pasta(raiz, 'enriquecido', banca)
    e.mkdir(parents=True, exist_ok=True)
    (e / f'{nome}.json').write_text(json.dumps({'lote': nome, 'assuntosNovos': [], 'questoes': saida}, ensure_ascii=False), encoding='utf-8')
    if rodar('conferir.py', nome):
        sys.exit(1)
    sys.stdout.flush()
    sys.exit(rodar('pacote.py', str(pasta(raiz, 'lotes', banca) / f'{nome}.json'), nnn, nnn))
else:
    sys.exit('use novas ou fechar')
