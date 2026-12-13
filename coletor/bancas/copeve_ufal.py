"""COPEVE/UFAL (copeve.ufal.br). Lido em 13/12/2026: robots libera; /index.php?opcao=todosConcursos lista
~240 certames (idConcurso=N), a página de cada um traz /sistema/anexos/<certame>/Prova ... .pdf e
Gabaritos Definitivos/Preliminares. Concursos para prefeitura (Maceió, Marechal Deodoro, Viçosa) e IFAL/UFAL.

Configuração (`coleta`): max_certames (padrão 15, páginas lidas por execução), excluir (regex extra do nome).
"""
import re

from bs4 import BeautifulSoup

import acervo
from bancas import generico
from rede import ErroColeta
from texto import ano_do_texto, limpar_espacos

BASE = 'https://copeve.ufal.br/index.php'
# Vestibular, SiSU e afins não são concurso para cargo.
_NAO = re.compile(r'SiSU|PSS UFAL|Reop|Transfer|Reintegra|Portador|Pr[eé]-ENEM|Resid[eê]ncia|Exame de Sele|Escola T[eé]cnica de Artes UFAL|'
                  r'PAESPE|Distribui|Membros de Banc', re.I)


def links_de_certames(html: str) -> list:
    """[(id, nome)] da lista, do mais novo (maior id) para o mais antigo."""
    sopa = BeautifulSoup(html, 'html.parser')
    achados = {}
    for a in sopa.find_all('a', href=True):
        m = re.search(r'opcao=concurso&idConcurso=(\d+)', a['href'])
        if m:
            achados[m.group(1)] = limpar_espacos(a.get_text(' '))
    return sorted(achados.items(), key=lambda kv: -int(kv[0]))


def certame_da_pagina(html: str, url: str, ident: str, nome: str) -> dict:
    c = generico.certame_da_pagina(html, url, f'copeve-{ident}')
    c['nome'] = nome or c['nome']
    c['ano'] = ano_do_texto(c['nome'])
    c['orgao'], c['uf'] = nome, 'AL'
    docs = []
    for d in c['documentos']:
        if d['tipo'] not in ('caderno', 'gabarito_definitivo', 'gabarito_preliminar'):
            continue
        t = d['titulo']
        if d['tipo'] == 'caderno' and not re.match(r'\s*Prova\b', t, re.I):
            continue  # "Resultado das Provas", "Passo a passo - Atendimento especial provas"
        # "Prova - 01. Direito - Tipo 1" -> cargo "Direito"; "Prova Tipo 1" -> o próprio concurso.
        m = re.match(r'\s*Prova\s*-\s*(?:\d+\.\s*)?(.+?)\s*-\s*Tipo\s*\d+', t, re.I)
        d['cargo'] = (limpar_espacos(m.group(1)) if m else nome) if d['tipo'] == 'caderno' else None
        docs.append(d)
    c['documentos'] = docs
    return c


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    config = banca.get('coleta') or {}
    maximo = int(config.get('max_certames', 15))
    nao = re.compile(_NAO.pattern + (('|' + config['excluir']) if config.get('excluir') else ''), re.I)
    prontas = {c['id'] for c in (acervo.ler_catalogo(raiz, banca['slug']) if raiz else [])}
    r = cliente.obter_texto(f'{BASE}?opcao=todosConcursos')
    certames = []
    for ident, nome in links_de_certames(r.texto):
        if len(certames) >= maximo:
            break
        if f'copeve-{ident}' in prontas or nao.search(nome):
            continue
        try:
            rp = cliente.obter_texto(f'{BASE}?opcao=concurso&idConcurso={ident}')
        except ErroColeta as e:
            if getattr(e, 'bloqueante', False):
                raise
            log(f'copeve: {ident} falhou ({e})')
            continue
        c = certame_da_pagina(rp.texto, rp.url, ident, nome)
        if any(d['tipo'] == 'caderno' for d in c['documentos']):
            certames.append(c)
    log(f'copeve: {len(certames)} certames com caderno')
    return certames
