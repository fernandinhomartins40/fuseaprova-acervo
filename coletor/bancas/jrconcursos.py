"""JR Concursos — jrconcursos.com.br (agregador gratuito; robots.txt libera tudo).

Lido em 16/12/2026: os sitemaps post-sitemap1..4.xml listam cerca de 270 páginas de provas
("provas-da-prefeitura-de-...", "provas-saude-furb", ...). Cada página traz blocos `jr-provas-cargo` com o
título do cargo e itens `jr-provas-item`: órgão, edital e "Banca: X", "Ano: AAAA" e os links "Prova" e
"Gabarito" (PDFs em /wp-content/uploads/). O site não rotula o gabarito: entra como preliminar, salvo
`coleta.aceitar_gabarito_oficial` (mesma regra do JC e do Estude Grátis). Pula a FAU (coleta própria).

Configuração (`coleta`): max_certames (padrão 300), ano_minimo (padrão 2015).
"""
import hashlib
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

import acervo
from rede import ErroColeta
from texto import limpar_espacos, chave

BASE = 'https://jrconcursos.com.br'
SITEMAPS = [f'{BASE}/post-sitemap{i}.xml' for i in range(1, 9)]


def paginas_de_provas(xml: str) -> list:
    return [u for u in re.findall(r'<loc>([^<]+)</loc>', xml)
            if re.search(r'/provas?-', u) and 'simulado' not in u]


def itens_da_pagina(html: str, url: str, aceitar: bool = False) -> list:
    """Um certame por prova: caderno + gabarito do mesmo item."""
    sopa = BeautifulSoup(html, 'html.parser')
    saida = []
    for bloco in sopa.select('.jr-provas-cargo'):
        t = bloco.select_one('.jr-provas-cargo-title')
        cargo = limpar_espacos(t.get_text(' ')) if t else ''
        for item in bloco.select('.jr-provas-item'):
            o = item.select_one('.jr-provas-orgao')
            linhas = [limpar_espacos(x) for x in (o.get_text('\n') if o else '').split('\n') if x.strip()]
            banca = next((l.split(':', 1)[1].strip() for l in linhas if l.lower().startswith('banca:')), '')
            orgao = linhas[0] if linhas else ''
            a = item.select_one('.jr-provas-ano')
            m = re.search(r'(19|20)\d\d', a.get_text() if a else '')
            links = {limpar_espacos(x.get_text()).lower(): urljoin(url, x['href']) for x in item.find_all('a', href=True)}
            prova, gab = links.get('prova'), links.get('gabarito')
            if not (prova and gab and prova.lower().endswith('.pdf') and gab.lower().endswith('.pdf')):
                continue
            ident = 'jr-' + hashlib.sha1(prova.encode()).hexdigest()[:12]
            nome = f'{orgao} - {cargo}' if orgao else cargo
            tipo_gab = 'gabarito_definitivo' if aceitar else 'gabarito_preliminar'
            saida.append({'id': ident, 'nome': nome, 'orgao': orgao, 'uf': None, 'ano': int(m.group(0)) if m else None,
                          'urlPagina': url, 'bancaNome': banca, 'cargoDaPagina': cargo,
                          'documentos': [{'tipo': 'caderno', 'titulo': f'{nome} (caderno)', 'url': prova, 'cargo': cargo},
                                         {'tipo': tipo_gab, 'titulo': f'{nome} ({tipo_gab})', 'url': gab, 'cargo': cargo}]})
    return saida


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    cfg = banca.get('coleta') or {}
    maximo = int(cfg.get('max_certames', 300))
    ano_min = int(cfg.get('ano_minimo', 2015))
    aceitar = bool(cfg.get('aceitar_gabarito_oficial', False))
    prontas = {c['id'] for c in (acervo.ler_catalogo(raiz, banca['slug']) if raiz else [])}
    paginas = []
    for sm in SITEMAPS:
        try:
            paginas += paginas_de_provas(cliente.obter_texto(sm).texto)
        except ErroColeta as e:
            if getattr(e, 'bloqueante', False):
                raise
            break  # acabaram os sitemaps
    log(f'jrconcursos: {len(paginas)} páginas de provas')
    certames, vistos = [], set(prontas)
    for u in paginas:
        try:
            r = cliente.obter_texto(u)
        except ErroColeta as e:
            if getattr(e, 'bloqueante', False):
                raise
            continue
        for c in itens_da_pagina(r.texto, r.url, aceitar):
            if c['id'] in vistos or (c['ano'] or 0) < ano_min:
                continue
            if not c['bancaNome'] or re.search(r'\bFAU\b|UNICENTRO', chave(c['bancaNome'])):
                continue
            vistos.add(c['id'])
            certames.append(c)
            if len(certames) >= maximo:
                return certames
    return certames
