# Separa em lotes de 40 todas as questões de uma banca que ainda não foram resolvidas, venham do site dela
# ou dos agregadores (JR, Estude Grátis, JC), das provas mais novas para as mais antigas.
# Uso: python -I -X utf8 selecionar_banca.py <raiz do acervo> <slug> <regex da banca, minúsculo, sem acento> <Nome da banca>
# Saída: selecoes/banca-<slug>/ (mesma estrutura das outras seleções). Para o codex_lotes.py.
import json, pathlib, re, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from juntar_pacotes import norm
from selecionar import simples

raiz, slug, rx, nome = pathlib.Path(sys.argv[1]), sys.argv[2], re.compile(sys.argv[3]), sys.argv[4]
chave = lambda q: (norm(q['enunciado']), tuple(sorted(norm(a['texto']) for a in q['alternativas'])))
ler = lambda f: json.loads(f.read_text(encoding='utf-8'))

feitas = set()
for pac in [*raiz.glob(f'lotes/{slug}/*.json'), *raiz.glob(f'selecoes/*/lotes/{slug}/*.json')]:
    feitas |= {chave(q) for q in ler(pac)['questoes']}
sel = {}
for pasta in (slug, 'jrconcursos', 'estudegratis', 'jcconcursos'):
    for f in sorted((raiz / 'trabalho' / pasta).glob('lote-*.json')):
        d = ler(f)
        for q in d['questoes']:
            oc = [o for o in q['ocorrencias'] if pasta == slug or rx.search(simples(d['provas'].get(o['url'], {}).get('banca')))]
            k = chave(q)
            if not oc or k in feitas or k in sel:
                continue
            sel[k] = ({**q, 'ocorrencias': oc}, {o['url']: {**d['provas'][o['url']], 'banca': nome} for o in oc})
todas = sorted(sel.values(), key=lambda t: -max((p.get('ano') or 0) for p in t[1].values()))
destino = raiz / 'selecoes' / f'banca-{slug}'
(destino / 'trabalho' / slug).mkdir(parents=True)  # já existe = em uso: não sobrescreve
for f in ('bancas.json', 'assuntos-prod.tsv'):
    shutil.copy(raiz / f, destino / f)
for i in range(0, len(todas), 40):
    parte, provas = todas[i:i + 40], {}
    for _, p in parte:
        provas.update(p)
    lote = {'lote': f'lote-{i // 40 + 1:03d}', 'provas': provas, 'questoes': [{**q, 'numero': n} for n, (q, _) in enumerate(parte, 1)]}
    (destino / 'trabalho' / slug / f'{lote["lote"]}.json').write_text(json.dumps(lote, ensure_ascii=False, indent=1), encoding='utf-8')
print(f'{nome}: {len(todas)} questões em {(len(todas) + 39) // 40} lotes')
