"""Avança SP — avancasp.org.br (plataforma selecao.net.br, a mesma da Objetiva).

Lido em 13/12/2026: cada certame fica em /informacoes/<id>/, com ids sequenciais. A página traz
"PROVA - <CARGO> <data>" (caderno por cargo) e "GABARITO OFICIAL - DEFINITIVO", em PDFs no CDN
anexos*.selecao.net.br. As listas (/index/1/, /index/2/, /index/abertos/) só mostram os ~20 mais
novos, então o catálogo percorre os ids do maior visto até 1. Id que não existe (404) é pulado.
"""
import re

from bancas import generico
from rede import ErroColeta

BASE = 'https://avancasp.org.br'
LISTAS = [f'{BASE}/index/1/', f'{BASE}/index/2/', f'{BASE}/index/abertos/']


def maior_id(cliente, log=print) -> int:
    ids = [0]
    for url in LISTAS:
        r = cliente.obter_texto(url)
        ids += [int(i) for i in re.findall(r'/informacoes/(\d+)/', r.texto)]
    return max(ids)


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    config = banca.get('coleta') or {}
    topo = int(config.get('id_maximo') or maior_id(cliente, log))
    minimo = int(config.get('id_minimo', 1))
    maximo = int(config.get('max_certames', 400))
    log(f'{banca["slug"]}: ids de {topo} até {minimo} (no máximo {maximo})')
    certames = []
    for ident in range(topo, minimo - 1, -1):
        if len(certames) >= maximo:
            break
        url = f'{BASE}/informacoes/{ident}/'
        try:
            r = cliente.obter_texto(url)
        except ErroColeta as e:
            if getattr(e, 'bloqueante', False):
                raise
            continue  # 404 ou erro passageiro: pula o id
        c = generico.certame_da_pagina(r.texto, r.url, str(ident))
        if c['documentos']:
            certames.append(c)
    return generico.paginas_extras(cliente, banca, certames, log)
