"""Instituto Univida (institutounivida.org.br, Paraná). Lido em 16/12/2026: /concursos e /concursos-finalizados
listam tudo numa página; cada /concurso/<nome> traz 1 PDF por cargo ("Prova Obj 29 TEN - Técnico em Enfermagem",
"PROVA OBJETIVA - 61-VIG - Vigilante", "PROVA OBJETIVA - ZELADOR") e o "GABARITO DEFINITIVO" de todos os cargos.
Configuração (`coleta`): ano_minimo (padrão 2022).
"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

import acervo
from bancas import generico
from rede import ErroColeta
from texto import limpar_espacos

SITE = 'https://www.institutounivida.org.br'


def cargo_da_prova(titulo: str):
    t = limpar_espacos(re.sub(r'<.*', '', titulo))
    m = re.match(r'PROVA OBJ(?:ETIVA)?\.?\s*[-–]?\s*(?:\d+\s*[-–]?\s*[A-Z0-9]{2,4}\s*[-–]\s*)?(.+?)(?:\s*Arquivo)?$', t, re.I)
    return m.group(1) if m else None


def certame_da_pagina(html: str, url: str, ident: str) -> dict:
    sopa = BeautifulSoup(html, 'html.parser')
    nome = limpar_espacos(sopa.h1.get_text(' ')) if sopa.h1 else ident
    docs = []
    for a in sopa.find_all('a', href=True):
        u, t = urljoin(url, a['href']), limpar_espacos(a.get_text(' '))
        if not u.lower().endswith('.pdf') or '/sistemauploads/' not in u:
            continue
        cargo = cargo_da_prova(t)
        if cargo:
            docs.append({'tipo': 'caderno', 'titulo': t, 'url': u, 'cargo': cargo})
        elif re.search(r'GABARITOS?\s+DEFINITIVOS?', t, re.I) and not re.search(r'RECURSO', t, re.I):
            docs.append({'tipo': 'gabarito_definitivo', 'titulo': t, 'url': u, 'cargo': None})
    m = re.search(r'20\d\d', ident) or re.search(r'\d\d/\d\d/(20\d\d)', sopa.get_text(' '))
    ano = int(m.group(m.lastindex or 0)) if m else None
    uf = re.search(r'\b(PR|SC|SP|TO|MS|RS)\b', nome)
    return {'id': f'univida-{ident}', 'nome': nome, 'orgao': re.sub(r'^Pref\b\.?', 'Prefeitura', nome), 'uf': uf.group(1) if uf else 'PR',
            'ano': ano, 'urlPagina': url, 'documentos': list({d['url']: d for d in docs}.values())}


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    ano_minimo = int((banca.get('coleta') or {}).get('ano_minimo', 2022))
    prontas = {c['id'] for c in (acervo.ler_catalogo(raiz, banca['slug']) if raiz else [])
               if any(d['tipo'] == 'gabarito_definitivo' for d in c['documentos'])}
    links = {}
    for lista in ('concursos', 'concursos-finalizados'):
        r = cliente.obter_texto(f'{SITE}/{lista}')
        links.update(generico.links_de_certame(r.texto, r.url, r'/concurso/([^/]+)$', {'www.institutounivida.org.br'}))
    certames = []
    for ident, u in links.items():
        if f'univida-{ident}' in prontas or ident.startswith('teste'):
            continue
        try:
            r = cliente.obter_texto(u)
        except ErroColeta as e:
            if getattr(e, 'bloqueante', False):
                raise
            log(f'univida: {ident} falhou ({e})')
            continue
        c = certame_da_pagina(r.texto, r.url, ident)
        if any(d['tipo'] == 'caderno' for d in c['documentos']) and (c['ano'] or ano_minimo) >= ano_minimo:
            certames.append(c)
    log(f'univida: {len(certames)} certames com caderno')
    return certames
