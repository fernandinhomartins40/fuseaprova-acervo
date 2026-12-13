# Pareia cada caderno baixado das provas FAU 2026 com o gabarito DEFINITIVO do certame.
# Uso: python -I -X utf8 parear.py <pasta fau-2026> <saida mapa.json>
# Mesma identificação pela capa do faltam.py (órgão, data e cargo).
import difflib, json, pathlib, re, sys, unicodedata
import pymupdf

base = pathlib.Path(sys.argv[1])
saida = pathlib.Path(sys.argv[2])

# slug: (órgão no padrão do PCI, palavra da capa, data da prova, ano)
CERTAMES = {
    'pmm2': ('Pref. Marmeleiro/PR', 'MARMELEIRO', '01/02/2026'),
    'pmai': ('Pref. Ariranha do Ivaí/PR', 'ARIRANHA', '09/08/2026'),
    'pmv': ('Pref. Verê/PR', 'VERÊ', '08/02/2026'),
    'cis-5rs': ('CIS 5ª RS - Guarapuava/PR', 'CIS', '17/05/2026'),
    'pmbz': ('Pref. Borrazópolis/PR', 'BORRAZÓPOLIS', '21/06/2026'),
    'pmpf2': ('Pref. Paula Freitas/PR', 'PAULA FREITAS', '28/06/2026'),
    'pmr2026': ('Pref. Realeza/PR', 'REALEZA', '05/07/2026'),
    'pmsf2026': ('Pref. Salgado Filho/PR', 'SALGADO FILHO', '26/07/2026'),
    'pmrac2026': ('Pref. Rio Azul/PR', 'RIO AZUL', '16/08/2026'),
    'pmrae2026': ('Pref. Rio Azul/PR', 'RIO AZUL', '16/08/2026'),
    'pmbei2026': ('Pref. Boa Esperança do Iguaçu/PR', 'BOA ESPERANÇA', '23/08/2026'),
    'cmi2026': ('Câmara de Imbituva/PR', 'IMBITUVA', '13/09/2026'),
}

def slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')

def cargos_do_gabarito(pdf):
    t = '\n'.join(p.get_text() for p in pymupdf.open(pdf))
    cargos = []
    for l in (x.strip() for x in t[t.find('segue'):].split('\n')[1:]):
        if re.match(r'(DOS RECURSOS|LEGENDA)', l) or re.search(r', \d{1,2} de [a-zç]+ de 20\d\d', l):
            break
        if not l or re.fullmatch(r'\**[A-EX]\**|\d{1,3}|\*+X?', l) or re.match(r'(GABARITO|CONCURSO P|PROCESSO SELETIVO)', l):
            continue
        if re.search(r'[A-ZÀ-Ú]{3}', l) and l == l.upper():
            cargos.append(l)
    return cargos

def capa(pdf):
    try:
        t = pymupdf.open(pdf)[0].get_text()
    except Exception:
        return None
    cargo = re.search(r'CARGO:\s*(.+)', t) or re.search(r'(?:EMPREGO|FUN[CÇ][AÃ]O|PROGRAMA|[AÁ]REA(?: PROFISSIONAL)?):\s*(.+)', t)
    data = re.search(r'DATA DA PROVA:\s*(\d{2}/\d{2}/\d{4})', t)
    return {'texto': t[:400].upper(), 'cargo': cargo.group(1).strip() if cargo else None, 'data': data.group(1) if data else None}

gabaritos, arquivo_gab = {}, {}
for c in CERTAMES:
    pdfs = sorted((base / 'fau-oficial' / c).glob('GABARITO_DEFINITIVO*.pdf'))
    assert len(pdfs) == 1, (c, pdfs)
    gabaritos[c] = cargos_do_gabarito(pdfs[0])
    arquivo_gab[c] = str(pdfs[0])

cadernos = [p for p in base.glob('qconcursos/**/*-prova.pdf')]
cadernos += [p for p in base.glob('fau-oficial/**/*.pdf') if not re.match(r'(GABARITO|EDITAL|RETIFICACAO)', p.name)]
cadernos += list(base.glob('manual/**/*.pdf'))
cadernos += list(pathlib.Path('C:/FuseDev/provas/cadernos').glob('*ariranha*2026.pdf'))
itens, vistos, fora = [], set(), []
for pdf in sorted(cadernos):
    k = capa(pdf)
    if not k or not k['cargo']:
        fora.append((str(pdf), 'capa sem cargo')); continue
    candidatos = [c for c, (_, chave, data) in CERTAMES.items() if chave in k['texto'] and k['data'] in (None, data)]
    achou = None
    for c in candidatos:
        nomes = {slug(x): x for x in gabaritos[c]}
        s = slug(k['cargo'])
        perto = [s] if s in nomes else difflib.get_close_matches(s, nomes.keys(), n=1, cutoff=0.86)
        perto = perto or [n for n in nomes if sorted(n.split('-')) == sorted(s.split('-'))][:1]
        if perto:
            achou = (c, nomes[perto[0]]); break
    if not achou:
        fora.append((str(pdf), f"capa: {k['cargo']} / {k['data']}")); continue
    if achou in vistos:
        continue  # mesmo caderno baixado de duas fontes
    vistos.add(achou)
    c, cargo = achou
    gab = arquivo_gab[c]
    # Retificação do definitivo só para este cargo (07/07/2026).
    if c == 'pmbz' and slug(cargo) == 'assistente-de-secretaria-escolar':
        gab = str(base / 'fau-oficial/pmbz/RETIFICACAO_GABARITO_DEFINITIVO_-_BORRAZOPOLIS_29_assinado.pdf')
    itens.append({'certame': c, 'orgao': CERTAMES[c][0], 'data': CERTAMES[c][2], 'cargoGabarito': cargo,
                  'cargoCapa': k['cargo'], 'caderno': str(pdf), 'gabarito': gab})

saida.write_text(json.dumps(itens, ensure_ascii=False, indent=1), encoding='utf-8')
por = {}
for i in itens:
    por[i['certame']] = por.get(i['certame'], 0) + 1
print(json.dumps(por), 'total', len(itens))
print('fora:', *fora, sep='\n  ')
