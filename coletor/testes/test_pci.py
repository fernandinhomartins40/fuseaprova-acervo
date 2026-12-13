import json

from conftest import TransporteFalso, fixture
import pci
from rede import Cliente


def test_parse_lista_do_pci():
    r = pci.parse_lista(fixture('pci_lista.html'))
    assert r['paginaAtual'] == 2 and r['totalPaginas'] == 3
    assert len(r['provas']) == 4  # a repetida sai
    p = r['provas'][1]
    assert p['cargo'] == 'Advogado' and p['ano'] == 2026
    assert p['orgao'] == 'Pref. Terra Roxa/PR' and p['uf'] == 'PR' and p['orgaoNome'] == 'Pref. Terra Roxa'
    assert p['url'] == 'https://www.pciconcursos.com.br/provas/download/advogado-prefeitura-terra-roxa-pr-fau-unicentro-2026'
    assert not p['url'].endswith('.pdf')


def test_organizadoras_e_slug():
    html = ('<a href="/provas/fundatec" title="Provas FUNDATEC">FUNDATEC</a>'
            '<a href="https://www.pciconcursos.com.br/provas/instituto-mais">INSTITUTO MAIS</a>'
            '<a href="/provas/download/x-2020">x</a><a href="/provas/objetiva-concursos">OBJETIVA CONCURSOS</a>')
    orgs = pci.parse_organizadoras(html)
    assert [o['slug'] for o in orgs] == ['fundatec', 'instituto-mais', 'objetiva-concursos']
    assert pci.achar_slug({'slug': 'fundatec', 'nome': 'Fundatec'}, orgs) == 'fundatec'
    assert pci.achar_slug({'slug': 'institutomais', 'nome': 'Instituto Mais'}, orgs) == 'instituto-mais'
    assert pci.achar_slug({'slug': 'objetivas', 'nome': 'Objetiva Concursos'}, orgs) == 'objetiva-concursos'
    assert pci.achar_slug({'slug': 'vunesp', 'nome': 'Vunesp'}, orgs) is None


def test_catalogar_incremental(raiz, relogio):
    pagina1 = fixture('pci_lista.html').replace('<strong>2</strong>', '<strong>1</strong>')
    t = TransporteFalso({
        'https://www.pciconcursos.com.br/robots.txt': (200, fixture('pci_robots.txt')),
        'https://www.pciconcursos.com.br/provas/': (200, '<a href="/provas/instituto-mais">Instituto Mais</a>'),
        'https://www.pciconcursos.com.br/provas/instituto-mais': (200, pagina1),
        'https://www.pciconcursos.com.br/provas/instituto-mais/2': (200, '<table id="lista_provas"><tbody></tbody></table>'),
    })
    c = Cliente(transporte=t, relogio=relogio, dormir=relogio.dormir)
    b = {'slug': 'institutomais', 'nome': 'Instituto Mais'}
    r = pci.catalogar(c, raiz, b, log=lambda m: None)
    assert r['novas'] == 4 and r['pciSlug'] == 'instituto-mais'
    salvo = json.loads((raiz / 'catalogo' / 'pci' / 'institutomais.json').read_text())
    assert len(salvo['provas']) == 4
    assert json.loads((raiz / 'bancas.json').read_text())['bancas'][0]['pci_slug'] == 'instituto-mais'
    # Segunda rodada: a página 1 só tem provas conhecidas -> para sem ler a 2.
    t.chamadas.clear()
    b['pci_slug'] = 'instituto-mais'
    r2 = pci.catalogar(c, raiz, b, log=lambda m: None)
    assert r2['novas'] == 0 and r2['paginasLidas'] == 1
    assert not any(u.endswith('.pdf') for u, _ in t.chamadas)
    orgs = pci.orgaos_da_banca(raiz, 'institutomais')
    assert orgs[0]['orgao'] == 'Pref. Imbituva/PR' or orgs[0]['provas'] >= 1
