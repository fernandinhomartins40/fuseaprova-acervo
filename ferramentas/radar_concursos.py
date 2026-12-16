"""Radar dos concursos abertos nas bancas que o acervo coleta: órgão, inscrições, data da prova, vagas e salário.

Uso: python -X utf8 ferramentas/radar_concursos.py saida.json
Lê só páginas públicas, pelo `rede.Cliente` (robots.txt e ritmo valem). Data que não está na página é procurada
no edital, e a origem fica em `fonteData` ("página" ou "edital"); sem certeza, `prova` fica vazia.
"""
import datetime
import json
import pathlib
import re
import sys
from urllib.parse import urljoin

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'coletor'))
from bs4 import BeautifulSoup  # noqa: E402

import pymupdf  # noqa: E402
import rede  # noqa: E402
from bancas import fepese, furb, generico, selecao_net, univida  # noqa: E402

PLATAFORMA = {
    'AMEOSC': ['ameosc.selecao.net.br'], 'Univali': ['univali.selecao.net.br'],
    'Selecon': ['selecon.selecao.net.br', 'selecon-mt.selecao.net.br'],
    'Objetiva': ['objetivas.selecao.net.br'], 'Consulpam': ['consulpam.selecao.net.br'],
    'EDUCA-PB': ['educapb.selecao.net.br'], 'Instituto Access': ['concursos.access.org.br'],
    'GAMA': ['gama.selecao.net.br'], 'FADCT': ['fadct.selecao.net.br'], 'INDEPAC': ['indepac.selecao.net.br'],
    'OMNI': ['www.omniconcursospublicos.com.br'],
}
D = r'(\d{1,2}/\d{1,2}/20\d\d)'
MESES = {m: i for i, m in enumerate('janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro'.split(), 1)}


def data(s: str):
    try:
        return datetime.datetime.strptime(s, '%d/%m/%Y').date()
    except ValueError:
        return None


def da_pagina(texto: str) -> dict:
    """Campos da página de um certame da plataforma selecao.net.br."""
    m = re.search(r'Inscrições:?\s*(?:de\s*)?' + D + r'[\d:\s]*a\s*' + D, texto)
    p = re.search(r'Data da prova:?\s*' + D, texto, re.I)
    reais = [float(x.replace('.', '').replace(',', '.')) for x in re.findall(r'R\$\s*([\d.]+,\d\d)', texto)]
    # "Data da prova: 17/01/2026" com inscrições até 04/01/2027: a banca errou o ano.
    if p and m and data(p.group(1)) < data(m.group(2)):
        certo = p.group(1)[:-4] + m.group(2)[-4:]
        p = re.match(D, certo) if data(certo) >= data(m.group(2)) else None
    return {'inicio': m and m.group(1), 'fim': m and m.group(2), 'prova': p and p.group(1), 'maiorSalario': max(reais, default=None)}


def prova_no_edital(texto: str, depois: datetime.date):
    """Data da prova objetiva no texto do edital: a mais citada perto de "prova objetiva/escrita", depois do fim das inscrições."""
    texto = re.sub(r'(\d{1,2})º? de (%s) de (20\d\d)' % '|'.join(MESES),
                   lambda m: f'{int(m[1]):02d}/{MESES[m[2].lower()]:02d}/{m[3]}', re.sub(r'\s+', ' ', texto), flags=re.I)
    votos = {}
    for m in re.finditer(r'aplicação da[s]? prova[s]?|realização da[s]? prova[s]?|(?:aplicaç|realizaç|realizad|aplicad|data)[^.;]{0,80}prova[s]?\s+(?:escrita|objetiva|teórica)|prova[s]?\s+(?:escrita|objetiva|teórica)[^.;]{0,60}(?:realizad|aplicad|data|dia)', texto, re.I):
        for d in re.findall(D, texto[m.start():m.end() + 130]):
            x = data(d)
            if x and x.weekday() >= 5 and x > depois and (x - depois).days < 200:  # prova é no fim de semana; dia útil é gabarito
                votos[x] = votos.get(x, 0) + 1
    return max(votos, key=lambda x: (votos[x], -x.toordinal())).strftime('%d/%m/%Y') if votos else None


def editais(html: str, url: str) -> list:
    """PDFs de edital da página, o mais provável (abertura) primeiro."""
    links = [(a.get_text(' ', strip=True), urljoin(url, a['href'])) for a in BeautifulSoup(html, 'html.parser').find_all('a', href=True)]
    links = [(t, u) for t, u in links if '.pdf' in u.lower() and re.search(r'edital', t, re.I) and 'anexos.cdn.' not in u]
    bons = [x for x in links if not re.search(r'extrato|retific|errata|homolog|isen|anexo|resultado|recurso|inscri', x[0], re.I)]
    bons.sort(key=lambda x: not re.search(r'abertura|completo|consolidad|concurso p|processo sel', x[0], re.I))
    return list(dict.fromkeys(u for _, u in bons + links))


def completar(c: dict, cliente, html: str, url: str):
    if c.get('prova') or not c.get('fim'):
        return c
    for u in editais(html, url)[:5]:
        try:
            doc = pymupdf.open(stream=cliente.obter_binario(u).conteudo, filetype='pdf')
        except Exception as e:  # um edital ruim não derruba o radar
            print('  edital:', str(e)[:120])
            continue
        c['prova'] = prova_no_edital('\n'.join(p.get_text() for p in doc), data(c['fim']))
        if c['prova']:
            c['fonteData'], c['edital'] = 'edital', u
            break
    return c


def plataforma(cliente, banca: str, host: str) -> list:
    achados = []
    for pg in range(1, 12):
        r = cliente.obter_texto(f'https://{host}/index/1/?&ord=&dir=&pg={pg}&q=&pp=10')
        novos = [t for t in selecao_net.certames_da_lista(r.texto, r.url) if t[0] not in {a[0] for a in achados}]
        if not novos:
            break
        achados += novos
    saida = []
    for _, u, nome in achados:
        r = cliente.obter_texto(u)
        c = {'banca': banca, 'nome': nome, 'url': u, **da_pagina(BeautifulSoup(r.texto, 'html.parser').get_text('\n', strip=True))}
        c['fonteData'] = 'página' if c['prova'] else None
        if c['fim'] and data(c['fim']) >= datetime.date.today() - datetime.timedelta(days=60):
            saida.append(completar(c, cliente, r.texto, u))
    return saida


def por_sitemap(cliente, banca: str, host: str, maximo: int = 60) -> list:
    """FURB e FAFIPA: domínio próprio, lista só no sitemap; lê os certames mais novos."""
    saida, xml = [], cliente.obter_texto(f'https://{host}/sitemap.xml').texto
    for _, u in furb.certames_do_sitemap(xml)[:maximo]:
        try:
            r = cliente.obter_texto(u)
        except rede.ErroColeta as e:
            print(' ', u, str(e)[:100])
            continue
        c = {'banca': banca, 'nome': generico.titulo_da_pagina(r.texto), 'url': u,
             **da_pagina(BeautifulSoup(r.texto, 'html.parser').get_text('\n', strip=True))}
        c['fonteData'] = 'página' if c['prova'] else None
        if c['fim'] and data(c['fim']) >= datetime.date.today() - datetime.timedelta(days=60):
            saida.append(completar(c, cliente, r.texto, u))
    return saida


def da_univida(cliente) -> list:
    saida, r = [], cliente.obter_texto('https://www.institutounivida.org.br/concursos')
    for ident, u in generico.links_de_certame(r.texto, r.url, r'/concurso/([^/]+)$', {'www.institutounivida.org.br'}):
        if not re.search(r'20(2[6-9])$', ident):
            continue
        p = cliente.obter_texto(u)
        t = BeautifulSoup(p.texto, 'html.parser').get_text(' ', strip=True)
        m = re.search(r'Início das inscrições\s*' + D + r'.{0,40}?Fim das inscrições\s*' + D + r'(?:.{0,40}?Data do concurso\s*' + D + ')?', t)
        c = {'banca': 'Univida', 'nome': univida.certame_da_pagina(p.texto, u, ident)['orgao'], 'url': u,
             'inicio': m and m[1], 'fim': m and m[2], 'prova': m and m[3], 'fonteData': 'página'}
        if c['fim'] and data(c['fim']) >= datetime.date.today() - datetime.timedelta(days=60):
            saida.append(c)
    return saida


def cronograma_fepese(texto: str) -> dict:
    """Datas da aba Cronograma da FEPESE, com as células separadas por " | "."""
    i = re.search(r'\| Per[íi]odo de inscriç[^|]*\| ' + D + ' - ' + D, texto, re.I)
    p = re.search(r'\| (?:Aplicação da )?Provas? (?:Objetiva|Escrita)[^|]*\| ' + D, texto, re.I)
    return {'inicio': i and i[1], 'fim': i and i[2], 'prova': p and p[1], 'fonteData': 'página' if p else None}


def da_fepese(cliente) -> list:
    saida = []
    for s in fepese.sites_da_lista(json.loads(cliente.obter_texto(fepese.API + '1').texto))[:25]:
        r = cliente.obter_texto(s['url'])
        u = next((a['href'] for a in BeautifulSoup(r.texto, 'html.parser').find_all('a', href=True) if 'go=cronograma' in a['href']), None)
        if u:
            t = BeautifulSoup(cliente.obter_texto(urljoin(r.url, u)).texto, 'html.parser').get_text(' | ', strip=True)
            c = {'banca': 'FEPESE', 'nome': t.split(' | ')[0], 'orgao': s['nome'], 'url': s['url'], **cronograma_fepese(t)}
            if c['fim'] and data(c['fim']) >= datetime.date.today() - datetime.timedelta(days=60):
                saida.append(c)
    return saida


if __name__ == '__main__':
    cliente, tudo = rede.Cliente(), []
    fontes = [(b, lambda b=b, h=h: plataforma(cliente, b, h)) for b, hs in PLATAFORMA.items() for h in hs]
    so = sys.argv[2:]  # nomes de bancas, para rodar só algumas
    for nome, f in [*fontes, ('FURB', lambda: por_sitemap(cliente, 'FURB', 'concursos.furb.br')),
                    ('FAFIPA', lambda: por_sitemap(cliente, 'FAFIPA', 'concursos.fundacaofafipa.org.br')),
                    ('Univida', lambda: da_univida(cliente)), ('FEPESE', lambda: da_fepese(cliente))]:
        if so and nome not in so:
            continue
        try:
            achou = f()
            print(nome, len(achou), flush=True)
            tudo += achou
        except rede.ErroColeta as e:
            print(nome, 'ERRO', str(e)[:200], flush=True)
        pathlib.Path(sys.argv[1]).write_text(json.dumps(tudo, ensure_ascii=False, indent=1), encoding='utf-8')
