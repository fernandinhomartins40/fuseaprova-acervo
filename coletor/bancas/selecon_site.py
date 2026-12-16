"""Selecon pelo site institucional (selecon.org.br, WordPress; robots.txt só fecha /wp-admin/).

Lido em 16/12/2026: concursos-sitemap1..2.xml listam ~280 páginas /concursos/<slug>/ desde 2021. Cada página
tem um acordeão (jet-accordion); a seção "Provas e Gabaritos" (ou "Caderno de Questões...") traz frases
"Clique ... acesse o Gabarito Final/as Provas" seguidas de um link por cargo, com PDFs em /wp-content/uploads/ ou /pdfs/.
Os cadernos de 2021 a 2025 continuam lá (a plataforma selecao.net.br, lida por selecon.py, só cobre 2023+ e
guarda os anexos num CDN que o robots.txt fecha). Gabarito entra só quando é final/oficial/definitivo, com o
texto do link como cargo, igual ao do caderno; sem par, o item fica `sem definitivo`.
"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

import acervo
from rede import ErroColeta
from texto import limpar_espacos

BASE = 'https://selecon.org.br'
SITEMAPS = [f'{BASE}/concursos-sitemap{i}.xml' for i in (1, 2)]
SECAO = re.compile(r'prova|gabarit|caderno', re.I)
SECAO_NAO = re.compile(r'pr[áa]tica|resultado|cart[ãa]o|t[íi]tulo|reda[çc][ãa]o|recurso', re.I)


def paginas(xml: str) -> list:
    return [u for u in re.findall(r'<loc>([^<]+)</loc>', xml) if '/concursos/' in u]


def documentos(html: str, url: str) -> list:
    sopa = BeautifulSoup(html, 'html.parser')
    docs = []
    for item in sopa.select('.jet-accordion__item'):
        t = item.select_one('.jet-toggle__control')
        titulo = limpar_espacos(t.get_text(' ')) if t else ''
        if not SECAO.search(titulo) or SECAO_NAO.search(titulo):
            continue
        modo = ''
        for el in item.select_one('.jet-toggle__content-inner').find_all(['p', 'strong', 'a']):
            texto = limpar_espacos(el.get_text(' '))
            if el.name != 'a':
                if re.search(r'clique|acesse', texto, re.I):
                    modo = texto
                continue
            href = urljoin(url, el.get('href', ''))
            if 'selecon.org.br/' not in href or not href.lower().endswith('.pdf'):
                continue
            nome = href.rsplit('/', 1)[1]
            if re.search(r'resultado|edital|anexo|recurso|convoca|retific|homolog|classifica', nome + ' ' + texto, re.I):
                continue
            gab = re.search(r'gabarit', modo, re.I) or re.match(r'gab\b|gab[-_ ]', nome, re.I) or re.match(r'gab\b', texto, re.I)
            if gab:
                if re.search(r'prelim|\bpre\b', modo + ' ' + nome + ' ' + texto, re.I):
                    continue
                docs.append({'tipo': 'gabarito_definitivo', 'titulo': f'Gabarito – {texto}', 'url': href, 'cargo': texto})
            elif re.search(r'prova|caderno|quest', modo, re.I) or not modo:
                docs.append({'tipo': 'caderno', 'titulo': f'Prova – {texto}', 'url': href, 'cargo': texto})
    return list({d['url']: d for d in docs}.values())


def certame(html: str, url: str) -> dict:
    sopa = BeautifulSoup(html, 'html.parser')
    nome = limpar_espacos((sopa.title.get_text() if sopa.title else '').split(' - INSTITUTO')[0])
    m = re.search(r'20[12]\d', nome + ' ' + url)
    slug = url.rstrip('/').rsplit('/', 1)[1]
    return {'id': f'selecon-site-{slug}', 'nome': nome, 'orgao': nome, 'uf': None, 'ano': int(m.group(0)) if m else None,
            'urlPagina': url, 'lidoEm': acervo.hoje(), 'documentos': documentos(html, url)}


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    cfg = banca.get('coleta') or {}
    maximo, ano_minimo = int(cfg.get('max_certames_site', 300)), int(cfg.get('ano_minimo', 2021))
    lidos = {c['id'] for c in (acervo.ler_catalogo(raiz, banca['slug']) if raiz else [])
             if c['id'].startswith('selecon-site-') and any(d['tipo'] == 'gabarito_definitivo' for d in c['documentos'])}
    urls = []
    for sm in SITEMAPS:
        try:
            urls += paginas(cliente.obter_texto(sm).texto)
        except ErroColeta as e:
            if getattr(e, 'bloqueante', False):
                raise
    certames = []
    for u in urls:
        if len(certames) >= maximo:
            break
        if 'selecon-site-' + u.rstrip('/').rsplit('/', 1)[1] in lidos:
            continue
        try:
            r = cliente.obter_texto(u)
        except ErroColeta as e:
            if getattr(e, 'bloqueante', False):
                raise
            log(f'selecon-site: {u} falhou ({e})')
            continue
        c = certame(r.texto, r.url)
        if c['ano'] and c['ano'] < ano_minimo or not any(d['tipo'] == 'caderno' for d in c['documentos']):
            continue
        certames.append(c)
    log(f'selecon-site: {len(urls)} páginas, {len(certames)} concursos com caderno')
    return certames
