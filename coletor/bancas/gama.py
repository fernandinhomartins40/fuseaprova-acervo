"""GAMA Consultoria (gama.selecao.net.br), plataforma selecao.net.br. Lido em 16/12/2026: 1 PDF por cargo
("PROVA OBJETIVA PARA O CARGO DE MOTORISTA 30/11/2026"). Anexos antigos ficam em anexos.cdn (robots proíbe).
Configuração (`coleta`): max_certames (padrão 40), ano_minimo (padrão 2021).
"""
from bancas import selecao_net

HOSTS = ['gama.selecao.net.br']


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    return selecao_net.catalogar_plataforma(cliente, banca, HOSTS, 'gama', log, raiz, montar=selecao_net.montar_prova_objetiva)
