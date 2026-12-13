"""Estude Grátis — estudegratis.com.br/provas (agregador gratuito; robots.txt libera /provas e /images).

Lido em 13/12/2026: /provas?tag=<ano> e /provas/pagina/<n>?tag=<ano> listam as provas (tags de 2005 a 2019;
nada de 2020 em diante). Cada /provas/prova-<cargo>-<órgão>-<ano> traz o caderno
(/images/provas/prova-<...>.pdf) e o gabarito (/images/provas/gabarito-prova-<...>.pdf). O site nunca
rotula o gabarito como definitivo, então entra como `gabarito_preliminar`. A banca real vem do texto
da página ("pela banca <nome> - <SIGLA> ... no ano de"), e vai em `bancaNome`.
Pula a FAU e a FAU-Unicentro (a FAU tem coleta própria).

Configuração (`coleta`): anos (padrão 2019..2008, nessa ordem), max_paginas_por_ano (padrão 60),
max_certames (padrão 40).
"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

import acervo
from rede import ErroColeta
from texto import limpar_espacos, chave

BASE = 'https://www.estudegratis.com.br'
_PROVA = re.compile(r'^/provas/(prova-[a-z0-9-]+)/?$')
_BANCA = re.compile(r'pela banca\s+(.+?)\s+no ano de', re.I)
_CARGO = re.compile(r'para o cargo de\s+(.+?)(?:\s+-\s+.*)?\.', re.I)


def links_de_provas(html: str) -> list:
    sopa = BeautifulSoup(html, 'html.parser')
    saida, vistos = [], set()
    for a in sopa.find_all('a', href=True):
        m = _PROVA.match(a['href'].split('?')[0].replace(BASE, ''))
        if m and m.group(1) not in vistos:
            vistos.add(m.group(1))
            saida.append((m.group(1), urljoin(BASE, m.group(0))))
    return saida


def banca_da_pagina(texto: str) -> str:
    """"...pela banca Vestibular da Universidade Estadual Paulista - VUNESP - VUNESP no ano de" -> "VUNESP"."""
    m = _BANCA.search(texto)
    if not m:
        return ''
    nome = limpar_espacos(m.group(1))
    partes = [p.strip() for p in nome.split(' - ') if p.strip()]
    return partes[-1] if partes else nome


def certame_da_prova(html: str, url: str, ident: str, aceitar: bool = False) -> dict:
    sopa = BeautifulSoup(html, 'html.parser')
    titulo = limpar_espacos(sopa.h1.get_text(' ')) if sopa.h1 else ident
    texto = limpar_espacos(sopa.get_text(' '))
    docs, vistos = [], set()
    for a in sopa.find_all('a', href=True):
        h = urljoin(url, a['href'])
        if '/images/provas/' not in h or not h.lower().endswith('.pdf') or h in vistos:
            continue
        vistos.add(h)
        nome = h.rsplit('/', 1)[-1]
        tipo = (('gabarito_definitivo' if aceitar else 'gabarito_preliminar') if nome.startswith('gabarito-') else 'edital' if nome.startswith('edital-')
                else 'caderno' if nome.startswith('prova-') else 'outro')
        docs.append({'tipo': tipo, 'titulo': f'{titulo} ({tipo})', 'url': h, 'cargo': titulo})
    m = re.search(r'-(20\d\d)(?:-\d+)?$', ident)
    mc = _CARGO.search(texto)
    banca = banca_da_pagina(texto)
    return {'id': ident, 'nome': titulo, 'orgao': titulo, 'uf': None, 'ano': int(m.group(1)) if m else None,
            'urlPagina': url, 'documentos': docs, 'bancaNome': banca,
            'cargoDaPagina': limpar_espacos(mc.group(1)) if mc else None}


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    cfg = banca.get('coleta') or {}
    maximo = int(cfg.get('max_certames', 40))
    anos = cfg.get('anos') or list(range(2019, 2007, -1))
    max_pag = int(cfg.get('max_paginas_por_ano', 60))
    # Mesma regra do JC: o gabarito sem rótulo só vale com coleta.aceitar_gabarito_oficial (decisão do dono).
    aceitar = bool(cfg.get('aceitar_gabarito_oficial', False))
    prontas = {c['id'] for c in (acervo.ler_catalogo(raiz, banca['slug']) if raiz else [])
               if not (aceitar and any(d['tipo'] == 'gabarito_preliminar' for d in c['documentos']))}
    certames = []
    for ano in anos:
        for pag in range(1, max_pag + 1):
            url = f'{BASE}/provas?tag={ano}' if pag == 1 else f'{BASE}/provas/pagina/{pag}?tag={ano}'
            try:
                r = cliente.obter_texto(url)
            except ErroColeta as e:
                if getattr(e, 'bloqueante', False):
                    raise
                break
            links = links_de_provas(r.texto)
            log(f'estudegratis/{ano}: página {pag}, {len(links)} provas')
            if not links:
                break
            for ident, u in links:
                if ident in prontas:
                    continue
                if len(certames) >= maximo:
                    return certames
                try:
                    rp = cliente.obter_texto(u)
                except ErroColeta as e:
                    if getattr(e, 'bloqueante', False):
                        raise
                    continue
                c = certame_da_prova(rp.texto, rp.url, ident, aceitar)
                if not c['bancaNome'] or re.search(r'\bFAU\b|UNICENTRO', chave(c['bancaNome'])):
                    continue
                if any(d['tipo'] == 'caderno' for d in c['documentos']) and \
                        any(d['tipo'].startswith('gabarito') for d in c['documentos']):
                    c['documentos'] = [d for d in c['documentos'] if d['tipo'] != 'edital']
                    if c['cargoDaPagina']:
                        for d in c['documentos']:
                            d['cargo'] = c['cargoDaPagina']
                    certames.append(c)
    return certames
