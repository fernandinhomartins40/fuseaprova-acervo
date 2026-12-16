"""Selecon (selecon.org.br), pela plataforma selecao.net.br. A home só aponta para os subdomínios
selecon.selecao.net.br e selecon-mt.selecao.net.br (Lido em 13/12/2026: 2023 a 2026, ~60 certames).
Configuração (`coleta`): max_certames (padrão 40), ano_minimo (padrão 2021).
"""
from bancas import selecao_net, selecon_site

HOSTS = ['selecon.selecao.net.br', 'selecon-mt.selecao.net.br']


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    # O site institucional guarda os cadernos de 2021 a 2025; a plataforma, os de 2023 em diante.
    return selecao_net.catalogar_plataforma(cliente, banca, HOSTS, 'selecon', log, raiz) + selecon_site.catalogar(cliente, banca, log, raiz)
