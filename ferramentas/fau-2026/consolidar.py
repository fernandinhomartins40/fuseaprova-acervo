# Junta as questões extraídas dos cadernos FAU 2026: tira as repetidas entre cargos e as que já
# existem no banco, e monta os lotes de trabalho (até 40 questões, sem separar texto de apoio).
# Uso: python -I -X utf8 consolidar.py <imp26> <pasta de saída>
import hashlib, json, pathlib, re, sys, unicodedata
from collections import defaultdict

d = pathlib.Path(sys.argv[1])
out = pathlib.Path(sys.argv[2])
mapa = json.loads((d / 'mapa2.json').read_text(encoding='utf-8'))

def norm(s):
    s = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', s or '')
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r'[^a-z0-9]+', '', s)

def chaves(apoio, enun, alts):
    corpo = norm(enun) + '|' + '|'.join(norm(a) for a in alts)
    return hashlib.sha1((norm(apoio) + '#' + corpo).encode()).hexdigest(), hashlib.sha1(corpo.encode()).hexdigest()

def area_do_cargo(c):
    k = norm(c)
    regras = [
        (r'cuidadorresidente|educadorsocial|pedagogosocial|atendentesocial|assistentesocial|advogado|procurador', 'social_juridico'),
        (r'tecnico(em|de)enfermagem|agentecomunitario|endemias|saudebucal|consultoriodentario|cuidadosdentarios|higienedental|atendentedefarmacia|vigilanciaemsaude|auxiliardelaboratorio|auxiliardesaneamento', 'saude_medio'),
        (r'medic|enfermeir|fisioterap|fonoaud|nutricion|odontolog|cirurgiaodentista|farmaceut|psicolog|terapeutaocupacional|vigilanciasanitaria|inspetorsanitario', 'saude_superior'),
        (r'professor|educadorinfantil|atendentedecreche|monitoreducacional|pedagogo|instrutor|educadorfisico', 'educacao'),
        (r'secretariaescolar', 'educacao'),
        (r'servicosgerais|servente|zelador|gari|vigia|cozinheir|padeiro', 'servicos_gerais'),
        (r'motorista|operadorde|mecanic|eletricista|pedreiro|borracheiro|assistenteoperacional|defesacivil', 'operacional'),
        (r'administrativ|secretarioexecutivo|tesoureiro|contador|auditor|administrador|comunicacao|informatica|arquiteto|engenheiro|tecnicoagricola|fiscal', 'administrativo'),
    ]
    for r, a in regras:
        if re.search(r, k):
            return a
    raise ValueError(f'cargo sem área: {c}')

# Questões que já estão no banco (publicada, revisão, anulada, retirada).
banco_full, banco_corpo = {}, defaultdict(list)
for linha in (d / 'prod-questoes.jsonl').read_text(encoding='utf-8').splitlines():
    if not linha.startswith('{'):
        continue
    q = json.loads(linha)
    alts = [a['texto'] for a in sorted(q['alts'], key=lambda a: a['letra'])]
    kf, kc = chaves(q['apoio'], q['enun'], alts)
    banco_full.setdefault(kf, q)
    banco_corpo[kc].append(q)

unicas, ordem, problemas, conflitos = {}, [], [], []
ja_no_banco = []
for m in mapa:
    ext = json.loads((d / 'extraido' / f"{m['id']}.json").read_text(encoding='utf-8'))
    area = area_do_cargo(m['cargo'])
    for i in ext['itens']:
        q = i['questao']
        if not q or len(q['alternativas']) != 5 or not q['enunciado'] or i['status'] not in ('rascunho', 'anulada'):
            problemas.append({'caderno': m['id'], 'numero': i['numero'], 'problemas': i['problemas']})
            continue
        alts = [a['texto'] for a in q['alternativas']]
        if [a['letra'] for a in q['alternativas']] != list('ABCDE'):
            problemas.append({'caderno': m['id'], 'numero': i['numero'], 'problemas': ['letras fora de ordem']})
            continue
        kf, kc = chaves(q['textoApoio'], q['enunciado'], alts)
        anulada = i['status'] == 'anulada'
        gab = None if anulada else i['gabarito']
        oc = {'url': m['url'], 'numero': i['numero'], 'certame': m['certame'], 'cargo': m['cargo'], 'area': area,
              'anulada': anulada, 'gabarito': gab}
        db = banco_full.get(kf)
        if not db and kc in banco_corpo:
            cands = [x for x in banco_corpo[kc] if not x['apoio'] or not q['textoApoio']
                     or norm(x['apoio'])[:200] == norm(q['textoApoio'])[:200]]
            db = cands[0] if cands else None
        if db:
            ja_no_banco.append({**oc, 'disciplina': db['disc'], 'assunto': db['assunto'], 'areas': db['areas'],
                                'dbId': db['id'], 'dbStatus': db['status'], 'dbGab': db['gab'],
                                'textoApoio': q['textoApoio'], 'enunciado': q['enunciado'], 'alternativas': q['alternativas']})
            continue
        u = unicas.get(kf)
        if not u:
            u = unicas[kf] = {'chave': kf, 'disciplina': q['disciplina'] or 'especificos', 'secao': q['secao'],
                              'textoApoio': q['textoApoio'], 'enunciado': q['enunciado'], 'alternativas': q['alternativas'],
                              'gabaritoOficial': gab, 'anulada': anulada, 'avisos': [], 'ocorrencias': []}
            ordem.append(kf)
        elif (u['gabaritoOficial'], u['anulada']) != (gab, anulada):
            conflitos.append({'chave': kf, 'antes': [u['gabaritoOficial'], u['anulada']], 'agora': [gab, anulada], 'oc': oc})
        u['ocorrencias'].append(oc)
        for a in i['avisos']:
            if a not in u['avisos'] and not a.startswith('anulada no gabarito'):
                u['avisos'].append(a)

# Questão com gabarito diferente entre cargos (ex.: anulada só para um) vai para revisão.
em_conflito = {c['chave'] for c in conflitos}

lotes, atual, apoio_ant = [], [], None
for k in ordem:
    u = unicas[k]
    if len(atual) >= 40 and (not u['textoApoio'] or u['textoApoio'] != apoio_ant):
        lotes.append(atual); atual = []
    atual.append(u); apoio_ant = u['textoApoio']
if atual:
    lotes.append(atual)

for p in ('trabalho', 'cego'):
    (out / p).mkdir(parents=True, exist_ok=True)
for n, lote in enumerate(lotes, 1):
    nome = f'lote-{n:03d}'
    itens = []
    for pos, u in enumerate(lote, 1):
        cargos = sorted({f"{o['cargo']} ({o['certame']})" for o in u['ocorrencias']})
        areas = sorted({o['area'] for o in u['ocorrencias']}) if u['disciplina'] == 'especificos' else []
        itens.append({'numero': pos, 'chave': u['chave'], 'disciplina': u['disciplina'], 'secao': u['secao'],
                      'cargos': cargos, 'areasDasProvas': areas, 'avisos': u['avisos'],
                      'textoApoio': u['textoApoio'], 'enunciado': u['enunciado'], 'alternativas': u['alternativas'],
                      'gabaritoOficial': u['gabaritoOficial'], 'anulada': u['anulada'], 'conflito': u['chave'] in em_conflito,
                      'ocorrencias': u['ocorrencias']})
    (out / 'trabalho' / f'{nome}.json').write_text(json.dumps({'lote': nome, 'questoes': itens}, ensure_ascii=False, indent=1), encoding='utf-8')
    cego = [{k: v for k, v in it.items() if k not in ('gabaritoOficial', 'ocorrencias', 'chave')} for it in itens]
    (out / 'cego' / f'{nome}.json').write_text(json.dumps({'lote': nome, 'questoes': cego}, ensure_ascii=False, indent=1), encoding='utf-8')

(out / 'ja-no-banco.json').write_text(json.dumps(ja_no_banco, ensure_ascii=False, indent=1), encoding='utf-8')
(out / 'problemas.json').write_text(json.dumps({'extracao': problemas, 'conflitos': conflitos}, ensure_ascii=False, indent=1), encoding='utf-8')
disc = defaultdict(int)
for u in unicas.values():
    disc[u['disciplina']] += 1
print(f"únicas novas: {len(unicas)} ({dict(disc)}), anuladas: {sum(u['anulada'] for u in unicas.values())}")
print(f"ocorrências: {sum(len(u['ocorrencias']) for u in unicas.values())}, já no banco: {len(ja_no_banco)} "
      f"({len({x['dbId'] for x in ja_no_banco})} questões do banco)")
print(f"problemas de extração: {len(problemas)}, conflitos de gabarito: {len(conflitos)}, lotes: {len(lotes)}")
