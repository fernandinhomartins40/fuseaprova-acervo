"""Igeduc (igeduc.org.br), pela plataforma selecao.net.br (igeduc.selecao.net.br). Ver `selecao_net.py`.
Configuração (`coleta`): max_certames (padrão 40), ano_minimo (padrão 2021)."""
from bancas import selecao_net


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    return selecao_net.catalogar_plataforma(cliente, banca, ['igeduc.selecao.net.br'], 'igeduc', log, raiz)
