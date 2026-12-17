# Monta o pacote fuse-aprova/conteudo@1 com os lotes enriquecidos indicados, em lotes/<banca>/.
# Uso: python -I -X utf8 pacote.py <raiz do acervo> <banca> <saida.json> <lote-ini> <lote-fim>
# - questão única: `publicada` se a resposta própria bateu com o gabarito definitivo (ou a segunda
#   leitura confirmou) e não depende de imagem nem de lei mudada; senão `revisao`; anulada: `anulada`.
# - a mesma questão em outras provas (cargos): `rascunho`, só para guardar a origem.
# - enunciado, alternativas e gabarito nunca mudam. `fx` só corrige negrito (texto sem * idêntico).
import json, pathlib, re, sys
from collections import Counter
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _comum import ler, pasta, assuntos_prod, nome_da_banca

raiz, banca, saida = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3])
ini, fim = int(sys.argv[4]), int(sys.argv[5])
nomes = assuntos_prod(raiz, banca)
questoes, usados, provas, fora = [], [], {}, []
conta = Counter()

for n in range(ini, fim + 1):
    nome = f'lote-{n:03d}'
    t = ler(pasta(raiz, 'trabalho', banca) / f'{nome}.json')
    e = {x['n']: x for x in ler(pasta(raiz, 'enriquecido', banca) / f'{nome}.json')['questoes']}
    for q in t['questoes']:
        x = e[q['numero']]
        if q.get('anulada'):
            status = 'anulada'
        # O pacote não leva a figura: a questão só sai quando a imagem for anexada e conferida.
        elif x.get('img') or x.get('des') or x.get('rev') or q.get('conflito') or q.get('figuras'):
            status = 'revisao'
        elif x.get('r') == q['gabaritoOficial'] or x.get('seg') == q['gabaritoOficial']:
            status = 'publicada'
        else:
            status = 'revisao'
        apoio, enun = q.get('textoApoio'), q['enunciado']
        for antigo, novo in x.get('fx', []):
            assert antigo.replace('*', '') == novo.replace('*', ''), (nome, q['numero'], antigo)
            if enun.count(antigo) == 1:
                enun = enun.replace(antigo, novo)
            elif apoio and apoio.count(antigo) == 1:
                apoio = apoio.replace(antigo, novo)
            else:
                raise SystemExit(f'{nome} #{q["numero"]}: correção não encontrada: {antigo}')
        alts = [dict(a) for a in q['alternativas']]
        for letra, novo in x.get('corta', {}).items():  # texto de outra seção grudado no fim
            alt = next(a for a in alts if a['letra'] == letra)
            assert alt['texto'].startswith(novo) and len(novo) < len(alt['texto']), (nome, q['numero'], letra)
            alt['texto'] = novo
        if any(not a['texto'].strip() for a in alts):  # alternativas só em imagem: o validador recusa
            fora.append(f'{nome} #{q["numero"]}')
            continue
        conta[status] += 1
        base = {'disciplina': x['d'], 'assunto': x['a'], 'areas': x['ar'] if x['d'] == 'especificos' else [],
                'dificuldade': x['f'], 'textoApoio': apoio, 'enunciado': enun, 'alternativas': alts,
                'dica': x.get('di') or None, 'explicacao': x.get('ex') or None, 'dicaBolso': x.get('db') or None}
        for i, o in enumerate(q['ocorrencias']):
            st = status if i == 0 else ('anulada' if o.get('anulada') else 'rascunho')
            questoes.append({'prova': o['url'], 'numero': o['numero'], **base, 'gabarito': o['gabarito'], 'status': st,
                             **({'anuladaMotivo': 'Anulada pela banca no gabarito definitivo.'} if st == 'anulada' else {})})
            provas[o['url']] = t['provas'][o['url']]
            usados.append((x['d'], x['a']))

for k in dict.fromkeys(usados):
    if k not in nomes:
        raise SystemExit(f'assunto sem nome: {k[0]}:{k[1]}')
assuntos = [{'disciplina': k[0], 'slug': k[1], 'nome': nomes[k]} for k in dict.fromkeys([*usados, *nomes])]
def banca_da_prova(p):
    # Segurança (D57): prova sem banca vira FAU ativa no app. Só a banca `fau` pode sair como FAU.
    nome = (p.get('banca') or nome_da_banca(raiz, banca) or '').strip()
    if not nome:
        raise SystemExit(f'prova sem banca e {banca} sem nome em bancas.json: não monto o pacote')
    if banca != 'fau' and re.match(r'(?i)^\s*fau\b', nome):
        raise SystemExit(f'prova da banca {banca} com nome FAU ({nome}): ela ficaria visível em Palmital')
    return nome

lista = [{'url': u, 'cargo': p['cargo'], 'ano': p['ano'], 'orgao': p['orgao'], 'banca': banca_da_prova(p)}
         for u, p in sorted(provas.items())]
saida.parent.mkdir(parents=True, exist_ok=True)
saida.write_text(json.dumps({'formato': 'fuse-aprova/conteudo@1', 'assuntos': assuntos, 'provas': lista, 'questoes': questoes}, ensure_ascii=False), encoding='utf-8')
print(f'lotes {ini}–{fim}: únicas {dict(conta)}; linhas {len(questoes)} ({dict(Counter(q["status"] for q in questoes))}); provas {len(lista)}')
if fora:
    print('fora do pacote (alternativas só em imagem):', ', '.join(fora))
