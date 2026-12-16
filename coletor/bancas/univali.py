"""Univali (univali.selecao.net.br), plataforma selecao.net.br. Lido em 16/12/2026: a seção "PROVAS" traz um PDF
por cargo ("PROVAS – Zelador 14/12/2026") e o "Gabarito Oficial" é o definitivo. Anexos antigos ficam em
anexos.cdn (robots proíbe). Configuração (`coleta`): max_certames (padrão 40), ano_minimo (padrão 2021).
"""
import re

from bancas import selecao_net

HOSTS = ['univali.selecao.net.br']


def montar(cliente, html: str, url: str, ident: str, nome: str, log=print) -> dict:
    c = selecao_net.certame_da_pagina(html, url, ident, nome)
    docs = []
    for d in c['documentos']:
        if d['tipo'] == 'caderno':
            m = re.match(r'PROVAS\s*\W\s*(.+?)\s*(?:\d\d/\d\d/\d{4})?$', d['titulo'])
            if not m or 'anexos.cdn.' in d['url']:
                continue
            d = {**d, 'cargo': m.group(1)}
        docs.append(d)
    c['documentos'] = docs
    return c


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    return selecao_net.catalogar_plataforma(cliente, banca, HOSTS, 'univali', log, raiz, montar=montar)
