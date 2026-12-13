"""Indepac (indepac.org.br), pela plataforma selecao.net.br (indepac.selecao.net.br). Ver `selecao_net.py`.
Configuração (`coleta`): max_certames (padrão 40), ano_minimo (padrão 2021)."""
from bancas import selecao_net


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    return selecao_net.catalogar_plataforma(cliente, banca, ['indepac.selecao.net.br'], 'indepac', log, raiz)
