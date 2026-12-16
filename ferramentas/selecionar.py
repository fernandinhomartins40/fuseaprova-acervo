# Separa, dos lotes extraídos de uma banca, só as questões dos cargos de um concurso, em lotes de 40.
# Uso: python -I -X utf8 selecionar.py <raiz do acervo> <banca> <nome da seleção> <cargos.json>
# cargos.json: [{"cargo": "...", "provas": "<regex no nome do cargo da prova, sem acento, minúsculo>", "max": 120}]
# Saída: selecoes/<nome>/, com a mesma estrutura da raiz (trabalho/, bancas.json, assuntos-prod.tsv): as outras
# ferramentas rodam nela sem mudança, com RAIZ = selecoes/<nome>. Provas mais novas primeiro, sem repetir questão.
# Fica fora a questão de lei local de outro município (Lei Orgânica, Estatuto), que não serve ao concurso.
import json, pathlib, re, shutil, sys, unicodedata
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from juntar_pacotes import norm

LEI_LOCAL = re.compile(r'lei org[aâ]nica (do|municipal)|estatuto (do|dos) servidor|lei (complementar )?municipal|munic[ií]pio de [A-ZÁÉÍÓÚ]', re.I)


def simples(s):
    return unicodedata.normalize('NFD', s or '').encode('ascii', 'ignore').decode().lower()


def selecionar(lotes, cargos, municipio=''):
    """[(questão, prova, url)] na ordem dos cargos pedidos."""
    todas = []
    for l in lotes:
        for q in l['questoes']:
            o = q['ocorrencias'][0]
            todas.append((q, l['provas'].get(o['url'], {}), l['provas']))
    vistas, saida = set(), []
    for c in cargos:
        rx, n = re.compile(c['provas']), 0
        dele = [t for t in todas if any(rx.search(simples(t[2].get(o['url'], {}).get('cargo'))) for o in t[0]['ocorrencias'])]
        for q, p, provas in sorted(dele, key=lambda t: -(t[1].get('ano') or 0)):
            if n >= c.get('max', 120):
                break
            k = (norm(q['enunciado']), tuple(sorted(norm(a['texto']) for a in q['alternativas'])))
            if k in vistas or (LEI_LOCAL.search(q['enunciado']) and not (municipio and municipio in q['enunciado'])):
                continue
            vistas.add(k)
            saida.append((q, provas))
            n += 1
        print(f"{c['cargo']}: {n} questões")
    return saida


if __name__ == '__main__':
    raiz, banca, nome, spec = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3], pathlib.Path(sys.argv[4])
    arq = sorted((raiz / 'trabalho' / banca).glob('lote-*.json'))
    sel = selecionar([json.loads(f.read_text(encoding='utf-8')) for f in arq], json.loads(spec.read_text(encoding='utf-8')), nome.capitalize())
    destino = raiz / 'selecoes' / nome
    (destino / 'trabalho' / banca).mkdir(parents=True)  # já existe = seleção em uso: não sobrescreve
    for f in ('bancas.json', 'assuntos-prod.tsv'):
        shutil.copy(raiz / f, destino / f)
    for i in range(0, len(sel), 40):
        parte = sel[i:i + 40]
        provas = {o['url']: pv[o['url']] for q, pv in parte for o in q['ocorrencias']}
        lote = {'lote': f'lote-{i // 40 + 1:03d}', 'provas': provas,
                'questoes': [{**q, 'numero': n} for n, (q, _) in enumerate(parte, 1)]}
        (destino / 'trabalho' / banca / f'{lote["lote"]}.json').write_text(json.dumps(lote, ensure_ascii=False, indent=1), encoding='utf-8')
    print(len(sel), 'questões em', (len(sel) + 39) // 40, 'lotes')
