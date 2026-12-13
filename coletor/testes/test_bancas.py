import json

import pytest

from conftest import TransporteFalso, fixture
from bancas import adaptador, generico
from rede import Cliente

ROBOTS = (200, 'User-agent: *\nAllow: /\n', {'content-type': 'text/plain'})


def cliente(rotas, relogio):
    return Cliente(transporte=TransporteFalso(rotas), relogio=relogio, dormir=relogio.dormir)


def test_adaptador_escolhe_modulo_da_banca_ou_generico():
    assert adaptador('institutomais').__name__ == 'bancas.institutomais'
    assert adaptador('nao-existe').__name__ == 'bancas.generico'


def test_links_e_orgao():
    links = generico.links_de_certame(fixture('imais_lista.html'), 'https://www.institutomais.org.br/',
                                      r'/Concursos/Detalhe/(\d+)', {'www.institutomais.org.br'})
    assert links == [('450', 'https://www.institutomais.org.br/Concursos/Detalhe/450'),
                     ('451', 'https://www.institutomais.org.br/Concursos/Detalhe/451')]
    assert generico.orgao_do_titulo('Prefeitura Municipal de Itapeva / SP - Concurso Público - Edital nº 01/2026') \
        == ('Prefeitura Municipal de Itapeva', 'SP', 2026)


def test_documentos_por_contexto_e_definitivo_primeiro():
    docs = generico.documentos_da_pagina(fixture('generico_certame.html'), 'https://banca.exemplo/concurso/7')
    tipos = {d['url'].rsplit('/', 1)[1]: d for d in docs}
    assert docs[0]['url'].endswith('g1.pdf') and docs[0]['tipo'] == 'gabarito_definitivo'
    assert tipos['p1.pdf']['tipo'] == 'caderno' and tipos['p1.pdf']['cargo'] == 'Agente Administrativo'
    assert tipos['g0.pdf']['tipo'] == 'gabarito_preliminar'
    assert len(docs) == 4


def test_institutomais_catalogo(relogio, raiz):
    base = 'https://www.institutomais.org.br'
    rotas = {
        f'{base}/robots.txt': ROBOTS,
        f'{base}/': (200, fixture('imais_lista.html')),
        f'{base}/Concursos/ConcursosAbertos': (200, '<html><a href="/Concursos/Detalhe/452">X</a></html>'),
        f'{base}/Concursos/Detalhe/450': (200, fixture('imais_detalhe.html')),
        f'{base}/Concursos/Detalhe/451': (200, '<html><h2>Câmara Municipal de Modelândia - 2025</h2></html>'),
        f'{base}/Concursos/Detalhe/452': (200, '<html><h2>SAAE de Teste / MG - 2026</h2></html>'),
    }
    banca = {'slug': 'institutomais'}
    certames = adaptador('institutomais').catalogar(cliente(rotas, relogio), banca, log=lambda *_: None, raiz=raiz)
    assert [c['id'] for c in certames] == ['450', '451', '452']
    c = certames[0]
    assert (c['orgao'], c['uf'], c['ano']) == ('Prefeitura Municipal de Exemplópolis', 'SP', 2026)
    tipos = sorted(d['tipo'] for d in c['documentos'])
    assert tipos == ['edital', 'gabarito_definitivo', 'gabarito_preliminar', 'outro']
    assert not any(d['tipo'] == 'caderno' for d in c['documentos'])
    # páginas sem PDF viram amostra para criar fixture depois
    assert list((raiz / 'catalogo' / '_amostras' / 'institutomais').glob('*.html'))
    # respeitou o intervalo de 2 s entre requisições ao mesmo domínio
    assert all(d <= 2.0 for d in relogio.dormidas) and relogio.t >= 2.0 * 5


def test_generico_exige_configuracao(relogio):
    with pytest.raises(LookupError):
        generico.catalogar(cliente({}, relogio), {'slug': 'x'})


def test_generico_com_configuracao(relogio, raiz):
    rotas = {
        'https://banca.exemplo/robots.txt': ROBOTS,
        'https://banca.exemplo/encerrados': (200, '<a href="/concurso/7">C</a><a href="/sobre">s</a>'),
        'https://banca.exemplo/concurso/7': (200, fixture('generico_certame.html')),
    }
    banca = json.loads((raiz / 'bancas.json').read_text())['bancas'][1]
    certames = generico.catalogar(cliente(rotas, relogio), banca, log=lambda *_: None, raiz=raiz)
    assert len(certames) == 1 and certames[0]['uf'] == 'PR' and certames[0]['ano'] == 2025


def test_paginas_extras_do_orgao(relogio, raiz):
    """Etapa 5: caderno publicado só no site da prefeitura entra no certame da banca."""
    pref = 'https://www.teste.pr.gov.br'
    rotas = {
        f'{pref}/robots.txt': ROBOTS,
        f'{pref}/concursos/2025': (200, '<h1>Prefeitura de Teste</h1>'
                                        '<a href="/files/caderno-contador.pdf">Prova Objetiva - Contador</a>'),
    }
    banca = {'slug': 'institutomais', 'coleta': {'paginas_extras': [{'url': f'{pref}/concursos/2025', 'certame': '450'}]}}
    certames = [{'id': '450', 'nome': 'x', 'orgao': 'Prefeitura de Teste', 'uf': 'PR', 'ano': 2025,
                 'urlPagina': 'https://www.institutomais.org.br/Concursos/Detalhe/450',
                 'documentos': [{'tipo': 'gabarito_definitivo', 'titulo': 'Gabarito Final', 'url': 'g.pdf', 'cargo': None}]}]
    saida = generico.paginas_extras(cliente(rotas, relogio), banca, certames, log=lambda *_: None)
    tipos = [(d['tipo'], d['cargo']) for d in saida[0]['documentos']]
    assert ('caderno', 'Contador') in tipos and len(saida) == 1
    # Só com páginas extras, sem lista da banca:
    assert len(generico.catalogar(cliente(rotas, relogio), {'slug': 'x', 'coleta': {
        'paginas_extras': [{'url': f'{pref}/concursos/2025'}]}}, log=lambda *_: None)) == 1
