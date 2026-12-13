"""JC Concursos — jcconcursos.com.br/provas (agregador; robots.txt libera tudo, sem captcha).

Lido em 13/12/2026: /provas/por-organizadora/<org>?page=N lista as provas (50 por página) em
/provas/<slug>-<id>. Cada página de prova traz o caderno (/media/uploads/provas/provas/...pdf) e o
gabarito (/media/uploads/provas/gabaritos/...pdf). O gabarito é o PDF oficial da banca, mas quase
nunca diz "definitivo" (costuma ser o do dia da prova).

Regra do plano: só entra prova com gabarito DEFINITIVO. Por isso o gabarito do JC entra como
`gabarito_preliminar`, e a prova fica só no catálogo, a não ser que o dono ligue
`coleta.aceitar_gabarito_oficial: true` em bancas.json (aí ele entra como definitivo e a
conferência às cegas do Resolvedor manda para revisão o que divergir).

Configuração (bancas.json, banca `jcconcursos`, campo `coleta`):
    organizadoras   {slug do JC: nome da banca} (ex.: {"fepese": "FEPESE"}); obrigatório.
                    O nome vai para provas_origem.banca no app (nunca use a FAU aqui).
    max_paginas     páginas por organizadora (padrão 20)
    max_certames    provas por execução (padrão 300)
    aceitar_gabarito_oficial   ver acima (padrão false)
"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

import acervo
from bancas import generico
from rede import ErroColeta
from texto import limpar_espacos

BASE = 'https://jcconcursos.com.br'
_PROVA = re.compile(r'^/provas/([a-z0-9-]+-(\d+))/?$')


def links_de_provas(html: str) -> list:
    """[(id, url)] das provas de uma página de organizadora, sem repetir."""
    sopa = BeautifulSoup(html, 'html.parser')
    saida, vistos = [], set()
    for a in sopa.find_all('a', href=True):
        m = _PROVA.match(a['href'].split('?')[0])
        if m and 'por-organizadora' not in m.group(1) and m.group(2) not in vistos:
            vistos.add(m.group(2))
            saida.append((m.group(2), urljoin(BASE, m.group(0))))
    return saida


def certame_da_prova(html: str, url: str, ident: str, organizadora: str, aceitar: bool, nome_banca: str = '') -> dict:
    c = generico.certame_da_pagina(html, url, f'{organizadora}-{ident}')
    texto = limpar_espacos(BeautifulSoup(html, 'html.parser').get_text(' '))
    m = re.search(r'prova anterior do Concurso (.*?) para o cargo (.*?) com o gabarito', texto)
    cargo = limpar_espacos(m.group(2)) if m and limpar_espacos(m.group(2)) else limpar_espacos(c['nome'])
    if m and limpar_espacos(m.group(1)):
        c['orgao'] = limpar_espacos(m.group(1))
    docs = []
    for d in c['documentos']:
        if '/media/uploads/provas/provas/' in d['url']:
            d = {**d, 'tipo': 'caderno'}
        elif '/media/uploads/provas/gabaritos/' in d['url']:
            definitivo = aceitar or re.search(r'definitiv', d['titulo'], re.I)
            d = {**d, 'tipo': 'gabarito_definitivo' if definitivo else 'gabarito_preliminar'}
        else:
            continue
        # Um caderno e um gabarito por página: o cargo é o título da prova (o texto do link é só "Download").
        d['cargo'] = cargo[:120]
        docs.append(d)
    c['documentos'] = docs
    c['organizadora'] = organizadora
    c['bancaNome'] = nome_banca or organizadora
    return c


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    config = banca.get('coleta') or {}
    orgs = config.get('organizadoras') or {}
    if isinstance(orgs, list):
        orgs = {o: o for o in orgs}
    if not orgs:
        log('jcconcursos: defina coleta.organizadoras em bancas.json')
        return []
    max_pag = int(config.get('max_paginas', 20))
    maximo = int(config.get('max_certames', 300))
    aceitar = bool(config.get('aceitar_gabarito_oficial', False))
    # Já catalogadas não são lidas de novo, a não ser que o gabarito oficial tenha passado a valer.
    prontas = {c['id'] for c in (acervo.ler_catalogo(raiz, banca['slug']) if raiz else [])
               if not (aceitar and any(d['tipo'] == 'gabarito_preliminar' for d in c['documentos']))}
    certames = []
    vistos = {org: set() for org in orgs if org not in ('fau', 'unicentro')}  # com o nome FAU apareceria em Palmital
    # Uma página de cada organizadora por vez, para nenhuma banca grande gastar sozinha o limite do dia.
    for pag in range(1, max_pag + 1):
        for org in list(vistos):
            url = f'{BASE}/provas/por-organizadora/{org}' + (f'?page={pag}' if pag > 1 else '')
            try:
                r = cliente.obter_texto(url)
            except ErroColeta as e:
                if getattr(e, 'bloqueante', False):
                    raise
                del vistos[org]
                continue
            novos = [(i, u) for i, u in links_de_provas(r.texto) if i not in vistos[org]]
            log(f'jcconcursos/{org}: página {pag}, {len(novos)} provas')
            if not novos:
                del vistos[org]
                continue
            for ident, u in novos:
                vistos[org].add(ident)
                if f'{org}-{ident}' in prontas:
                    continue
                if len(certames) >= maximo:
                    return certames
                try:
                    rp = cliente.obter_texto(u)
                except ErroColeta as e:
                    if getattr(e, 'bloqueante', False):
                        raise
                    continue
                c = certame_da_prova(rp.texto, rp.url, ident, org, aceitar, orgs[org])
                if c['documentos']:
                    certames.append(c)
    return certames
