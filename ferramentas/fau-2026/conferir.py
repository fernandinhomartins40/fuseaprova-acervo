# Confere um lote enriquecido: campos válidos, uma entrada por questão e a resposta própria
# contra o gabarito definitivo. Mostra as que divergem, com a questão, para a segunda leitura.
# Uso: python -I -X utf8 conferir.py <imp26> <pasta importacao> <lote-NNN> [...]
import json, pathlib, sys

d = pathlib.Path(sys.argv[1])
w = pathlib.Path(sys.argv[2])
DISC = {'portugues', 'matematica', 'gerais', 'especificos'}
AREAS = {'administrativo', 'saude_medio', 'saude_superior', 'educacao', 'operacional', 'servicos_gerais', 'social_juridico'}
assuntos = set()
for l in (d / 'assuntos-prod.tsv').read_text(encoding='utf-8').splitlines():
    p = l.split('|')
    if len(p) >= 2:
        assuntos.add(f'{p[0]}:{p[1]}')
for f in sorted((w / 'enriquecido').glob('lote-*.json')):
    for a in json.loads(f.read_text(encoding='utf-8')).get('assuntosNovos', []):
        assuntos.add(f"{a['disciplina']}:{a['slug']}")

total_erros = 0
for nome in sys.argv[3:]:
    t = json.loads((w / 'trabalho' / f'{nome}.json').read_text(encoding='utf-8'))
    e = json.loads((w / 'enriquecido' / f'{nome}.json').read_text(encoding='utf-8'))
    por_n = {q['n']: q for q in e['questoes']}
    erros, diverge = [], []
    if len(por_n) != len(e['questoes']):
        erros.append('número repetido')
    for q in t['questoes']:
        x = por_n.get(q['numero'])
        ref = f"#{q['numero']}"
        if not x:
            erros.append(f'{ref}: falta'); continue
        if x.get('d') not in DISC: erros.append(f'{ref}: disciplina {x.get("d")}')
        if f"{x.get('d')}:{x.get('a')}" not in assuntos: erros.append(f"{ref}: assunto {x.get('d')}:{x.get('a')} desconhecido")
        ar = x.get('ar', [])
        if any(a not in AREAS for a in ar): erros.append(f'{ref}: área inválida {ar}')
        if x.get('d') == 'especificos' and not ar: erros.append(f'{ref}: específica sem área')
        if x.get('d') != 'especificos' and ar: erros.append(f'{ref}: comum com área')
        if x.get('f') not in (1, 2, 3): erros.append(f'{ref}: dificuldade')
        if q['anulada']:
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
        if q['textoApoio']:
            print('   APOIO:', q['textoApoio'][:600])
        print('  ', q['enunciado'])
        for a in q['alternativas']:
            print(f"   {a['letra']}) {a['texto']}")
sys.exit(1 if total_erros else 0)
