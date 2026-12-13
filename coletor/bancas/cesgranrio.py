"""Cesgranrio — duas fontes públicas, sem login nem captcha.

1) Portal novo (Angular, concursos.cesgranrio.org.br; 2023 em diante). O próprio site consome a API JSON aberta
   (lida em 13/12/2026; o host não tem robots.txt, 404 = liberado):
       GET /api/PortalEventos                          -> {data: {items: [{id, nome, nomeFantasia, cliente, dataInicio}]}}
       GET /api/PortalEventoConteudos/publico/<id>     -> {data: [{titulo, texto (HTML com <a href=PDF>)}]}
   Os blocos "PROVAS", "GABARITOS", "GABARITO FINAL"... trazem os PDFs (links assinados, públicos, com validade
   até 2036). Rotas /privado/ e /portal/login NÃO são usadas.
2) Site institucional WordPress (www.cesgranrio.org.br/concursos, /concurso/<slug>/): para os concursos
   anteriores ao portal novo (BB 2021/2022, Caixa 2021, BASA 2021, Banrisul 2022...) a página linka os PDFs do
   acervo antigo em inscricao.cesgranrio.com.br/storage.ashx?file=pdf/... (só o PDF; a home desse host pede
   reCAPTCHA e não é tocada). Páginas que só apontam para o portal novo ou para sistemas com login (ex.: CPNU
   2024, cpnu.cesgranrio.org.br/login) não rendem documentos e ficam de fora.

Gabarito `definitivo` = título com "final/definitivo/após recurso/alterado"; os demais são `preliminar`.

Configuração (`coleta`): ano_minimo (padrão 2021), max_certames (padrão 200), max_paginas (padrão 8).
"""
import json
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

import acervo
from rede import ErroColeta
from texto import ano_do_texto, chave, limpar_espacos

API = 'https://concursos.cesgranrio.org.br/api'
LISTA_WP = 'https://www.cesgranrio.org.br/concursos'
_SECAO = re.compile(r'^(PROVAS?|GABARITOS?)\b(?! DE )')  # "PROVAS", "GABARITOS - 17/03/2024", "PROVAS E GABARITOS"
_FORA = re.compile(r'\b(RESPOSTAS?|RECURSOS?|RESULTADO|LISTA|LISTAGEM|CONVOCACAO|LOCAL|DISCURSIVA|PADRAO|CARTAO|EDITAL)\b')
_GENERICO = re.compile(r'^(ACESSE( O| AQUI)*|CLIQUE AQUI|AQUI)\b')
_DEFINITIVO = re.compile(r'\b(FINAL|FINAIS|DEFINITIV[OA]S?|APOS (OS )?RECURSOS?|ALTERAD[OA]S?)\b')


def _tipo_e_cargo(secao: str, texto: str):
    """(tipo, cargo) de um link dentro de uma seção, ou None se não for caderno nem gabarito."""
    ks, kt = chave(secao), chave(texto)
    if _FORA.search(kt) or (_FORA.search(ks) and not re.search(r'GABARITOS? (APOS|FINAL)', ks)):
        return None
    generico = not kt or bool(_GENERICO.match(kt))
    if not generico and kt.startswith('PROVA'):
        tipo = 'caderno'
    elif not generico and kt.startswith('GABARITO'):
        tipo = 'gabarito'
    elif ks.startswith('GABARITO'):
        tipo = 'gabarito'
    elif ks.startswith('PROVA') and 'GABARITO' not in ks:
        tipo = 'caderno'
    else:
        return None
    if tipo == 'gabarito':
        tipo = 'gabarito_definitivo' if _DEFINITIVO.search(f'{ks} {kt}') else 'gabarito_preliminar'
    cargo = None if generico else limpar_espacos(re.sub(r'^(PROVAS?|GABARITOS?)\s*[-–—:]\s*', '', texto, flags=re.I))
    return tipo, cargo or None


def _links_pdf(html: str, base: str):
    """(texto, url) dos links para PDF do trecho de HTML."""
    for a in BeautifulSoup(html or '', 'html.parser').find_all('a', href=True):
        href = urljoin(base, a['href'].strip())
        if re.search(r'\.pdf(\?|$)', href, re.I):
            yield limpar_espacos(a.get_text(' ')), href


def documentos_do_portal(conteudos: list) -> list:
    docs, vistos = [], set()
    for bloco in conteudos:
        secao = limpar_espacos(bloco.get('titulo') or '')
        if not _SECAO.match(chave(secao)) or not bloco.get('publico', True):
            continue
        for texto, url in _links_pdf(bloco.get('texto'), API):
            r = _tipo_e_cargo(secao, texto)
            if r and url not in vistos:
                vistos.add(url)
                docs.append({'tipo': r[0], 'titulo': limpar_espacos(f'{secao} – {texto}') if r[1] else secao,
                             'url': url, 'cargo': r[1]})
    return docs


def certame_do_portal(ev: dict, conteudos: list) -> dict:
    nome = limpar_espacos(ev.get('nomeFantasia') or ev.get('nome') or str(ev['id']))
    orgao = limpar_espacos((ev.get('cliente') or {}).get('nome') or nome)
    return {'id': f"portal-{ev['id']}", 'nome': nome, 'orgao': orgao, 'uf': None,
            'ano': int((ev.get('dataInicio') or '0000')[:4]) or None,
            'urlPagina': f"https://concursos.cesgranrio.org.br/portal/avaliacoes/{ev['id']}",
            'documentos': documentos_do_portal(conteudos), 'bancaNome': 'Cesgranrio'}


def links_de_concursos(html: str) -> list:
    """(slug, url) dos /concurso/<slug>/ da página de lista, sem repetir e sem vestibulares."""
    achados, vistos = [], set()
    for a in BeautifulSoup(html, 'html.parser').find_all('a', href=True):
        m = re.match(r'https?://www\.cesgranrio\.org\.br/concurso/([a-z0-9-]+)/?$', a['href'])
        if m and m.group(1) not in vistos and 'vestibular' not in m.group(1):
            vistos.add(m.group(1))
            achados.append((m.group(1), a['href']))
    return achados


def certame_do_wp(html: str, url: str, ident: str) -> dict:
    sopa = BeautifulSoup(html, 'html.parser')
    h = sopa.find('h1') or sopa.find('title')
    nome = limpar_espacos(re.sub(r'\s*[–-]\s*Cesgranrio\s*$', '', h.get_text(' '))) if h else ident
    docs, vistos = [], set()
    for a in sopa.find_all('a', href=True):
        href = urljoin(url, a['href'].strip())
        if 'storage.ashx?file=' not in href or not re.search(r'\.pdf$', href, re.I) or href in vistos:
            continue
        texto = limpar_espacos(a.get_text(' '))
        # a página não separa em blocos: o texto do link decide ("GABARITO – PROVA A", "PROVA A – … – GABARITO 1")
        r = _tipo_e_cargo('', texto)
        if not r:  # texto só com o cargo ("TÉCNICO BANCÁRIO NOVO"): o nome do arquivo diz o que é
            arq = href.rsplit('/', 1)[-1].lower()
            r = _tipo_e_cargo('GABARITO' if 'gab' in arq else 'PROVA' if 'prova' in arq else '', texto)
        if r:
            vistos.add(href)
            docs.append({'tipo': r[0], 'titulo': texto, 'url': href, 'cargo': r[1]})
    return {'id': ident, 'nome': nome, 'orgao': nome, 'uf': None, 'ano': ano_do_texto(nome) or ano_do_texto(ident),
            'urlPagina': url, 'documentos': docs, 'bancaNome': 'Cesgranrio'}


def _util(c: dict) -> bool:
    tipos = {d['tipo'] for d in c['documentos']}
    return 'caderno' in tipos and bool(tipos & {'gabarito_definitivo', 'gabarito_preliminar'})


def _json(cliente, url):
    try:
        return json.loads(cliente.obter_texto(url, permitir_bloqueio=True).texto)['data']
    except (ErroColeta, ValueError, KeyError) as e:
        if getattr(e, 'bloqueante', False):
            raise
        return None


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    cfg = banca.get('coleta') or {}
    ano_min, maximo = int(cfg.get('ano_minimo', 2021)), int(cfg.get('max_certames', 200))
    prontas = {c['id'] for c in (acervo.ler_catalogo(raiz, banca['slug']) if raiz else [])}
    certames = []
    pag = 1
    while True:
        dados = _json(cliente, f'{API}/PortalEventos?page={pag}')
        if not dados:
            break
        for ev in dados.get('items', []):
            if f"portal-{ev['id']}" in prontas or int((ev.get('dataInicio') or '0000')[:4]) < ano_min:
                continue
            cont = _json(cliente, f"{API}/PortalEventoConteudos/publico/{ev['id']}")
            c = certame_do_portal(ev, cont or [])
            if _util(c):
                certames.append(c)
        if not dados.get('hasNextPage'):
            break
        pag += 1
    log(f'cesgranrio: {len(certames)} certames no portal novo')
    vistos = set()
    for p in range(1, int(cfg.get('max_paginas', 8)) + 1):
        try:
            r = cliente.obter_texto(LISTA_WP + ('' if p == 1 else f'/page/{p}'))
        except ErroColeta as e:
            if getattr(e, 'bloqueante', False):
                raise
            break
        novos = [(i, u) for i, u in links_de_concursos(r.texto) if i not in vistos]
        if not novos:
            break
        for ident, u in novos:
            vistos.add(ident)
            if ident in prontas or len(certames) >= maximo:
                continue
            try:
                rp = cliente.obter_texto(u)
            except ErroColeta as e:
                if getattr(e, 'bloqueante', False):
                    raise
                continue
            c = certame_do_wp(rp.texto, rp.url, ident)
            if (c['ano'] or 0) >= ano_min and _util(c):
                certames.append(c)
    log(f'cesgranrio: {len(certames)} certames no total')
    return certames
