"""AMEOSC (ameosc.selecao.net.br), plataforma selecao.net.br. Lido em 16/12/2026: cada cargo tem um .zip
("CADERNOS DE PROVA <CARGO>") com os tipos 1 a 4 da mesma prova ("31784-PEDAGOGO-1-MATRIZ.pdf"). Só entra o
tipo 1; o gabarito definitivo traz uma linha por tipo. Anexos de 2025 para trás ficam em anexos.cdn (robots proíbe).
Configuração (`coleta`): max_certames (padrão 40), ano_minimo (padrão 2021).
"""
import re
import zipfile

from bs4 import BeautifulSoup

from bancas import furb, selecao_net
from rede import ErroColeta, ErroRobots
from texto import limpar_espacos

HOSTS = ['ameosc.selecao.net.br']


def zips_de_caderno(html: str) -> list:
    """URLs dos .zip cujo título é de caderno (os outros trazem recursos, com nome de candidato)."""
    achados = {}
    for a in BeautifulSoup(html, 'html.parser').find_all('a', href=True):
        if a['href'].lower().endswith('.zip') and re.match(r'cadernos?\b', limpar_espacos(a.get_text(' ')), re.I):
            achados[a['href']] = True
    return list(achados)


def montar(cliente, html: str, url: str, ident: str, nome: str, log=print) -> dict:
    c = selecao_net.certame_da_pagina(html, url, ident, nome)
    c['documentos'] = [d for d in c['documentos'] if d['tipo'] != 'caderno']
    for z in zips_de_caderno(html):
        try:
            membros = furb.pdfs_do_zip(cliente.obter_binario(z).conteudo)
        except ErroRobots:
            continue
        except (ErroColeta, zipfile.BadZipFile) as e:
            if getattr(e, 'bloqueante', False):
                raise
            log(f'ameosc: {ident} zip falhou ({e})')
            continue
        c['documentos'] += [{'tipo': 'caderno', 'titulo': f'PROVAS – {m}', 'url': f'{z}#{m}', 'cargo': furb.cargo_do_arquivo(m)}
                            for m in membros if not re.search(r'-[2-9]-MATRIZ', m, re.I)]
    return c


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    return selecao_net.catalogar_plataforma(cliente, banca, HOSTS, 'ameosc', log, raiz, montar=montar)
