"""UPENET/UPE (upenet.com.br). Lido em 13/12/2026: /Paginas/UPE.html lista os concursos (prefeituras de PE,
guardas municipais, UPE); cada página traz PDFs em .../Provas_e_gaba/ (caderno, gabarito preliminar e
DEFINITIVO). Sem robots.txt (404 = liberado). Residência médica fica de fora.

Configuração (`coleta`): max_certames (padrão 15).
"""
import re
from urllib.parse import unquote, urljoin

from bs4 import BeautifulSoup

import acervo
from bancas import generico
from rede import ErroColeta
from texto import ano_do_texto, limpar_espacos, slug

BASE = 'https://www.upenet.com.br'
_NAO = re.compile(r'Resid[eê]ncia|RESID|Acesso do Candidato|INSCREVA|Colégio|CEDER|ADVOGADOS', re.I)
_PROVAS = re.compile(r'/provas?_?(e_)?gab|/provas?/', re.I)


def links_de_concursos(html: str) -> list:
    sopa = BeautifulSoup(html, 'html.parser')
    achados, vistos = [], set()
    for a in sopa.find_all('a', href=True):
        u = urljoin(BASE + '/Paginas/', a['href']).split('#')[0].split('?')[0]
        m = re.search(r'/concursos/((?:20\d\d/)?[^/]+)', u)
        nome = limpar_espacos(a.get_text(' '))
        if not m or 'concursos11' in u or _NAO.search(nome) or not nome or m.group(1) in vistos:
            continue
        vistos.add(m.group(1))
        achados.append((slug(m.group(1)), u, nome))
    return achados


def certame_da_pagina(html: str, url: str, ident: str, nome: str) -> dict:
    c = generico.certame_da_pagina(html, url, f'upenet-{ident}')
    c['nome'] = nome
    c['ano'] = ano_do_texto(nome) or ano_do_texto(url)
    docs = []
    for d in c['documentos']:
        u = unquote(d['url'])
        if not _PROVAS.search(u) or re.search(r'RESULTADO|COMENTAD|FORMA[CÇ][AÃ]O', u, re.I):
            continue
        t = limpar_espacos(re.sub(r'\.pdf$', '', unquote(d['titulo']), flags=re.I))
        if re.search(r'/Provas/', u) and not re.search(r'gabarito', u.rsplit('/', 1)[-1], re.I):
            tipo = 'caderno'
        elif re.search(r'gabarito', u + t, re.I):
            tipo = 'gabarito_definitivo' if re.search(r'definitiv', u + t, re.I) else 'gabarito_preliminar'
        elif d['tipo'] == 'caderno' or not re.search(r'gabarit|edital|comunicado', u, re.I):
            tipo = 'caderno'
        else:
            continue
        # Título do link é o cargo ("Assistente Administrativo", "CADERNO 02 / GUARDA MUNICIPAL").
        d.update(tipo=tipo, cargo=(d['cargo'] or t or nome) if tipo == 'caderno' else None)
        docs.append(d)
    c['documentos'] = docs
    return c


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    maximo = int((banca.get('coleta') or {}).get('max_certames', 15))
    prontas = {c['id'] for c in (acervo.ler_catalogo(raiz, banca['slug']) if raiz else [])}
    lista = cliente.obter_texto(f'{BASE}/Paginas/UPE.html')
    certames = []
    for ident, u, nome in links_de_concursos(lista.texto):
        if len(certames) >= maximo:
            break
        if f'upenet-{ident}' in prontas:
            continue
        try:
            rp = cliente.obter_texto(u)
        except ErroColeta as e:
            if getattr(e, 'bloqueante', False):
                raise
            log(f'upenet: {ident} falhou ({e})')
            continue
        c = certame_da_pagina(rp.texto, rp.url, ident, nome)
        if any(d['tipo'] == 'caderno' for d in c['documentos']):
            certames.append(c)
    log(f'upenet: {len(certames)} certames com caderno')
    return certames
