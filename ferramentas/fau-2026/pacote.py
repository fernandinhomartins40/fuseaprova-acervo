# Monta o pacote fuse-aprova/conteudo@1 (D15) com os lotes enriquecidos indicados.
# Uso: python -I -X utf8 pacote.py <imp26> <pasta importacao> <saida.json> <lote-ini> <lote-fim> [--com-ja-no-banco]
#
# - questão única: vai na prova da 1ª ocorrência, `publicada` se a resposta própria bateu com o
#   gabarito definitivo (ou a segunda leitura confirmou) e não depende de imagem nem de lei mudada;
#   senão `revisao`. Anulada pela banca: `anulada`.
# - a mesma questão nas outras provas (cargos) e as que já existiam no banco: `rascunho`, só para
#   guardar de onde veio (o mesmo que foi feito em outubro).
import json, pathlib, re, sys
from collections import Counter

d, w, saida = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
ini, fim = int(sys.argv[4]), int(sys.argv[5])
com_ja = '--com-ja-no-banco' in sys.argv

mapa = {m['url']: m for m in json.loads((d / 'mapa2.json').read_text(encoding='utf-8'))}
nomes = {}
for l in (d / 'assuntos-prod.tsv').read_text(encoding='utf-8').splitlines():
    p = l.split('|')
    if len(p) >= 3:
        nomes[(p[0], p[1])] = p[2]
for f in sorted((w / 'enriquecido').glob('lote-*.json')):
    for a in json.loads(f.read_text(encoding='utf-8')).get('assuntosNovos', []):
        nomes.setdefault((a['disciplina'], a['slug']), a['nome'])

# Título de seção do caderno que o extrator grudou no fim da alternativa (só no CIS, 2 casos).
GRUDADO = re.compile(r'\s+CONHECIMENTOS BÁSICOS DE INFORMÁTICA$')
# Folha de rascunho da redação que o extrator grudou na alternativa E da última questão (Borrazópolis).
REDACAO = re.compile(r'\s+FOLHA RASCUNHO DA PROVA DISSERTATIVA.*$', re.S)

def alternativas(lista):
    return [{'letra': a['letra'], 'texto': REDACAO.sub('', GRUDADO.sub('', a['texto']))} for a in lista]

questoes, usados, provas = [], [], set()
status_conta = Counter()
fora = []  # alternativas só em imagem (texto vazio): o validador recusa, então ficam fora do banco
def add(q):
    questoes.append(q); provas.add(q['prova']); usados.append((q['disciplina'], q['assunto']))

for n in range(ini, fim + 1):
    nome = f'lote-{n:03d}'
    t = json.loads((w / 'trabalho' / f'{nome}.json').read_text(encoding='utf-8'))
    e = {x['n']: x for x in json.loads((w / 'enriquecido' / f'{nome}.json').read_text(encoding='utf-8'))['questoes']}
    for q in t['questoes']:
        x = e[q['numero']]
        if q['anulada']:
            status = 'anulada'
        elif x.get('img') or x.get('des') or x.get('rev') or q['conflito']:
            status = 'revisao'
        elif x.get('r') == q['gabaritoOficial'] or x.get('seg') == q['gabaritoOficial']:
            status = 'publicada'
        else:
            status = 'revisao'
        status_conta[status] += 1
        apoio, enun = q['textoApoio'], q['enunciado']
        # Correção só de marcação (destaque que o extrator pôs onde o caderno não tem): o texto
        # sem os asteriscos tem de continuar idêntico.
        for antigo, novo_txt in x.get('fx', []):
            assert antigo.replace('*', '') == novo_txt.replace('*', ''), (nome, q['numero'], antigo)
            if enun.count(antigo) == 1:
                enun = enun.replace(antigo, novo_txt)
            elif apoio and apoio.count(antigo) == 1:
                apoio = apoio.replace(antigo, novo_txt)
            else:
                raise SystemExit(f'{nome} #{q["numero"]}: correção não encontrada: {antigo}')
        alts = alternativas(q['alternativas'])
        # Texto do caderno que o extrator grudou no fim da alternativa (ex.: instruções da redação):
        # o que fica tem de ser o começo exato do texto extraído.
        for letra, novo_txt in x.get('corta', {}).items():
            alt = next(a for a in alts if a['letra'] == letra)
            assert alt['texto'].startswith(novo_txt) and len(novo_txt) < len(alt['texto']), (nome, q['numero'], letra)
            alt['texto'] = novo_txt
        if any(not a['texto'].strip() for a in alts):
            fora.append(f'{nome} #{q["numero"]}'); status_conta[status] -= 1
            continue
        base = {
            'disciplina': x['d'], 'assunto': x['a'], 'areas': x['ar'] if x['d'] == 'especificos' else [],
            'dificuldade': x['f'], 'textoApoio': apoio, 'enunciado': enun,
            'alternativas': alts,
            'dica': x.get('di') or None, 'explicacao': x.get('ex') or None, 'dicaBolso': x.get('db') or None,
        }
        for i, o in enumerate(q['ocorrencias']):
            st = status if i == 0 else ('anulada' if o['anulada'] else 'rascunho')
            add({'prova': o['url'], 'numero': o['numero'], **base, 'gabarito': o['gabarito'], 'status': st,
                 **({'anuladaMotivo': 'Anulada pela banca no gabarito definitivo.'} if st == 'anulada' else {})})

if com_ja:
    for o in json.loads((w / 'ja-no-banco.json').read_text(encoding='utf-8')):
        st = 'anulada' if o['anulada'] else 'rascunho'
        add({'prova': o['url'], 'numero': o['numero'], 'disciplina': o['disciplina'], 'assunto': o['assunto'],
             'areas': o['areas'] if o['disciplina'] == 'especificos' else [], 'dificuldade': 2,
             'textoApoio': o['textoApoio'], 'enunciado': o['enunciado'], 'alternativas': alternativas(o['alternativas']),
             'gabarito': o['gabarito'], 'status': st, 'dica': None, 'explicacao': None, 'dicaBolso': None,
             **({'anuladaMotivo': 'Anulada pela banca no gabarito definitivo.'} if st == 'anulada' else {})})

# Todos os assuntos, com o nome da produção: a reconstrução da trilha pode criar seção para um
# assunto que não está nos lotes (ex.: Eletricidade básica, que passou de 5 em 27/10) e o título
# da seção sai deste nome (sem ele, vira "Seção"). Os usados primeiro, na ordem dos lotes.
for chave in dict.fromkeys(usados):
    if chave not in nomes:
        raise SystemExit(f'assunto sem nome: {chave[0]}:{chave[1]}')
assuntos = [{'disciplina': k[0], 'slug': k[1], 'nome': nomes[k]} for k in dict.fromkeys([*usados, *nomes])]
lista_provas = [{'url': u, 'cargo': mapa[u]['cargo'], 'ano': 2026, 'orgao': mapa[u]['orgao']} for u in sorted(provas)]
pacote = {'formato': 'fuse-aprova/conteudo@1', 'assuntos': assuntos, 'provas': lista_provas, 'questoes': questoes}
saida.write_text(json.dumps(pacote, ensure_ascii=False), encoding='utf-8')
print(f'lotes {ini}–{fim}: únicas {dict(status_conta)}; linhas {len(questoes)} '
      f'({dict(Counter(q["status"] for q in questoes))}); provas {len(lista_provas)}; assuntos {len(assuntos)}')
if fora:
    print(f'fora do pacote (alternativas só em imagem): {", ".join(fora)}')
