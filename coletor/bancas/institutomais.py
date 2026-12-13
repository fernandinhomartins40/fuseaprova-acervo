"""Instituto Mais (IMAIS) — institutomais.org.br.

Lido em 13/12/2026: a home e /Concursos/ConcursosAbertos listam os certames em
/Concursos/Detalhe/<id>; cada página traz, sob "EDITAIS E COMUNICADOS", os PDFs em
/ckfinder/userfiles/files/... O "Comunicado de Divulgação do Gabarito Final e Definitivo" é um PDF
só, com um bloco por cargo ("101 – Auxiliar de Odontologia" e as letras; `*` = anulada).
A página NÃO publica o caderno de questões: sem caderno, o certame fica só no catálogo (os cadernos
precisam vir de outra fonte pública, como o site do órgão).
"""
from bancas import generico

CONFIG = {
    'listas': ['https://www.institutomais.org.br/', 'https://www.institutomais.org.br/Concursos/ConcursosAbertos'],
    'padrao_certame': r'/Concursos/Detalhe/(\d+)',
    'hosts': ['www.institutomais.org.br', 'institutomais.org.br'],
    'max_certames': 300,
}


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    config = {**CONFIG, **(banca.get('coleta') or {})}
    # As páginas extras (coleta.paginas_extras, etapa 5) entram em catalogar_config.
    return generico.catalogar_config(cliente, banca, config, log, raiz)
