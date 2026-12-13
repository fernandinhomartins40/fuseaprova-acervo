# Funções comuns das ferramentas do Resolvedor (qualquer banca).
# Layout (raiz = pasta do acervo): trabalho/<banca>/lote-NNN.json (com gabarito),
# cego/<banca>/lote-NNN.json (sem gabarito), enriquecido/<banca>/lote-NNN.json (resposta do Resolvedor),
# assuntos-prod.tsv (disciplina|slug|nome, exportado da produção) e lotes/<banca>/lote-NNN.json (saída).
import json, pathlib

AREAS = {'administrativo', 'saude_medio', 'saude_superior', 'educacao', 'operacional', 'servicos_gerais', 'social_juridico'}

def ler(p):
    return json.loads(pathlib.Path(p).read_text(encoding='utf-8'))

def pasta(raiz, tipo, banca):
    return pathlib.Path(raiz) / tipo / banca

def assuntos_prod(raiz, banca=None):
    """{(disciplina, slug): nome}, mais os assuntosNovos já propostos nos lotes enriquecidos da banca."""
    nomes = {}
    f = pathlib.Path(raiz) / 'assuntos-prod.tsv'
    if f.exists():
        for l in f.read_text(encoding='utf-8').splitlines():
            p = l.split('|')
            if len(p) >= 3:
                nomes[(p[0], p[1])] = p[2]
    if banca:
        for g in sorted(pasta(raiz, 'enriquecido', banca).glob('lote-*.json')):
            for a in ler(g).get('assuntosNovos', []):
                nomes.setdefault((a['disciplina'], a['slug']), a['nome'])
    return nomes

def nome_da_banca(raiz, slug):
    """Nome da banca em bancas.json (o que vai para provas_origem.banca no app)."""
    f = pathlib.Path(raiz) / 'bancas.json'
    if not f.exists():
        return None
    return next((b.get('nome') for b in ler(f).get('bancas', []) if b.get('slug') == slug), None)
