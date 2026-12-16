"""Instituto Access (concursos.access.org.br), plataforma selecao.net.br. Lido em 16/12/2026: 1 PDF por cargo e
por tipo ("PROVA OBJETIVA - PROFESSOR AUXILIAR - TIPO 4 - AZUL 30/11/2026"). Só entra o tipo 1. Anexos antigos
ficam em anexos.cdn (robots proíbe). Configuração (`coleta`): max_certames (padrão 40), ano_minimo (padrão 2021).
"""
from bancas import selecao_net

HOSTS = ['concursos.access.org.br']


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    return selecao_net.catalogar_plataforma(cliente, banca, HOSTS, 'access', log, raiz, montar=selecao_net.montar_prova_objetiva)
