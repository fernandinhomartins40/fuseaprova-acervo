# Junta todos os lotes prontos de uma banca (lotes/<banca>/lote-*.json) num pacote conteudo@1 só.
# Uso: python -I -X utf8 juntar_pacotes.py <raiz[,raiz2...]> <banca> <saida.json>
# Mais de uma raiz (ex.: .,selecoes/furb-agregadores): a ordem decide qual cópia fica publicada.
# A banca repete a mesma questão em vários cargos e certames, às vezes com as alternativas embaralhadas.
# Só a primeira cópia fica `publicada`, com as áreas de todas; as outras viram `rascunho` (guardam a
# origem). A ordem dos lotes é fixa, então juntar de novo com mais lotes mantém a mesma cópia publicada.
# Cópias com respostas certas diferentes vão todas para `revisao`.
import json, pathlib, re, sys, unicodedata
from collections import Counter, defaultdict


def norm(s):
    s = unicodedata.normalize('NFKD', s or '').lower()
    # Mantém sinais de conta: "x - 2" e "x + 2" são questões diferentes.
    return re.sub(r'[^\w+\-*/=<>%,.²³√]', '', ''.join(c for c in s if not unicodedata.combining(c)))


def juntar(pacotes):
    assuntos, provas, questoes, vistas = {}, {}, [], set()
    for p in pacotes:
        for a in p['assuntos']:
            assuntos.setdefault((a['disciplina'], a['slug']), a)
        for x in p['provas']:
            provas.setdefault(x['url'], x)
        for q in p['questoes']:
            ref = (q['prova'], q['numero'])
            if ref not in vistas:
                vistas.add(ref)
                questoes.append(dict(q))
    for q in questoes:  # sem assunto de verdade viraria uma seção "A classificar" na trilha
        if q['assunto'] == 'a-classificar' and q['status'] == 'publicada':
            q['status'] = 'revisao'
    grupos = defaultdict(list)
    for q in questoes:
        if q['status'] in ('publicada', 'rascunho', 'revisao'):
            grupos[(norm(q['enunciado']), tuple(sorted(norm(a['texto']) for a in q['alternativas'])))].append(q)
    for g in grupos.values():
        publicadas = [q for q in g if q['status'] == 'publicada']
        if not publicadas:
            continue
        if any(q['status'] == 'revisao' for q in g):  # uma cópia em revisão (figura, lei) segura todas
            for q in publicadas:
                q['status'] = 'revisao'
            continue
        certas = {norm(next(a['texto'] for a in q['alternativas'] if a['letra'] == q['gabarito'])) for q in g}
        if len(certas) > 1:
            for q in publicadas:
                q['status'] = 'revisao'
            continue
        fica = publicadas[0]
        if fica['disciplina'] == 'especificos':
            fica['areas'] = sorted({a for q in g if q['disciplina'] == 'especificos' for a in q['areas']})
        for q in publicadas[1:]:
            q['status'] = 'rascunho'
    return {'formato': 'fuse-aprova/conteudo@1', 'assuntos': list(assuntos.values()),
            'provas': list(provas.values()), 'questoes': questoes}


if __name__ == '__main__':
    raizes, banca, saida = sys.argv[1].split(','), sys.argv[2], pathlib.Path(sys.argv[3])
    arquivos = [f for r in raizes for f in sorted((pathlib.Path(r) / 'lotes' / banca).glob('lote-*.json'))]
    r = juntar([json.loads(f.read_text(encoding='utf-8')) for f in arquivos])
    saida.write_text(json.dumps(r, ensure_ascii=False), encoding='utf-8')
    print(f'{len(arquivos)} lotes, {len(r["provas"])} provas,', dict(Counter(q['status'] for q in r['questoes'])))
    print('publicadas por disciplina:', dict(Counter(q['disciplina'] for q in r['questoes'] if q['status'] == 'publicada')))
