# Monta mapa2.json: só os cadernos que ainda não estão no banco, com a chave (url) da prova
# no pacote e o nome do cargo no padrão do PCI. Uso: python -I -X utf8 preparar.py <imp26>
import json, pathlib, re, sys, unicodedata

d = pathlib.Path(sys.argv[1])
mapa = json.loads((d / 'mapa.json').read_text(encoding='utf-8'))

def slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')

MINUSC = {'de', 'da', 'do', 'das', 'dos', 'e', 'em', 'a', 'o', 'as', 'os', 'para', 'com', 'na', 'no', 'ao'}
SIGLAS = {'ESF', 'PSF', 'TI', 'SUS', 'RS', 'I', 'II', 'III', 'IV', 'V'}

def titulo(s):
    def palavra(w, i):
        nu = re.sub(r'[^\wÀ-ú]', '', w)
        if nu.upper() in SIGLAS and nu == nu.upper():
            return w
        if re.fullmatch(r'\d+H', w):
            return w.lower()
        if w.startswith("“"):
            return w
        lw = w.lower()
        if i > 0 and lw in MINUSC:
            return lw
        return '/'.join(p[:1].upper() + p[1:] for p in lw.split('/')) if not lw.startswith(('(', '“')) else lw
    return ' '.join(palavra(w, i) for i, w in enumerate(s.split()))

PCI = 'https://www.pciconcursos.com.br/provas/download/'
saida = []
for m in mapa:
    if m['certame'] == 'pmai':
        if m['cargoGabarito'] == 'AGENTE ADMINISTRATIVO III':
            m['url'] = PCI + 'agente-adminstrativo-iii-prefeitura-ariranha-do-ivai-pr-fau-unicentro-2026'
        elif m['cargoGabarito'] == 'CIRURGIÃO DENTISTA - ODONTOPEDIATRA':
            m['url'] = PCI + 'cirurgiao-dentista-odontopediatria-prefeitura-ariranha-do-ivai-pr-fau-unicentro-2026'
        else:
            continue  # já no banco (PCI)
    else:
        m['url'] = f"https://www.concursosfau.com.br/novo/concurso/{m['certame']}#{slug(m['cargoGabarito'])}"
    saida.append(m)

fono = 'C:/FuseDev/provas/cadernos/fonoaudiologo-prefeitura-rio-azul-pr-fau-unicentro-2026.pdf'
assert pathlib.Path(fono).exists()
rae = next(m for m in mapa if m['certame'] == 'pmrae2026')
saida.append({'certame': 'pmrae2026', 'orgao': rae['orgao'], 'data': rae['data'], 'cargoGabarito': 'FONOAUDIÓLOGO',
              'cargoCapa': 'FONOAUDIÓLOGO', 'caderno': fono, 'gabarito': rae['gabarito'],
              'url': PCI + 'fonoaudiologo-prefeitura-rio-azul-pr-fau-unicentro-2026'})

for m in saida:
    m['cargo'] = titulo(m['cargoGabarito'])
    m['id'] = f"{m['certame']}--{slug(m['cargoGabarito'])}"
saida.sort(key=lambda m: m['id'])
ids = [m['id'] for m in saida]
assert len(ids) == len(set(ids)), 'id repetido'
assert len({m['url'] for m in saida}) == len(saida), 'url repetida'
(d / 'mapa2.json').write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding='utf-8')
print(len(saida), 'cadernos')
for m in saida:
    print(f"{m['id']:60} {m['cargo']}")
