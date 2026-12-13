"""Cesgranrio: portal novo (API JSON pública) e páginas WordPress dos concursos antigos."""
import json

from conftest import TransporteFalso, fixture

from bancas import cesgranrio
from rede import Cliente

EVS = json.loads(fixture('cesgranrio_eventos.json'))['data']['items']
CONT = {k: v['data'] for k, v in json.loads(fixture('cesgranrio_conteudos.json')).items()}


def por_tipo(docs):
    r = {}
    for d in docs:
        r.setdefault(d['tipo'], []).append(d)
    return r


def test_portal_caixa_cadernos_por_cargo_e_gabarito_final():
    c = cesgranrio.certame_do_portal(next(e for e in EVS if e['id'] == 19), CONT['19'])
    t = por_tipo(c['documentos'])
    assert len(t['caderno']) == 6 and t['caderno'][0]['cargo'] == 'PROVA 1 - ARQUITETO'
    assert len(t['gabarito_definitivo']) == 1 and len(t['gabarito_preliminar']) == 1
    assert c['bancaNome'] == 'Cesgranrio' and c['ano'] == 2025 and c['orgao'] == 'CAIXA ECONÔMICA FEDERAL'
    # edital, resultado, recursos e cartão de confirmação não entram
    assert {d['tipo'] for d in c['documentos']} <= {'caderno', 'gabarito_definitivo', 'gabarito_preliminar'}


def test_portal_bnb_secao_mista_e_resposta_a_recursos_fora():
    c = cesgranrio.certame_do_portal(next(e for e in EVS if e['id'] == 10), CONT['10'])
    titulos = [d['titulo'] for d in c['documentos']]
    assert not any('RECURSOS' in t.upper() for t in titulos)
    t = por_tipo(c['documentos'])
    assert len(t['caderno']) == 3  # "PROVA ANALISTA BANCÁRIO 1 - GABARITO 1..3" são versões do caderno
    assert any(d['titulo'].startswith('GABARITO FINAL') for d in t['gabarito_definitivo'])
    assert all('SAS' not in d['url'] and 'sig=REDACTED' in d['url'] for d in c['documentos'])


def test_portal_sem_provas_nao_vira_certame():
    assert cesgranrio.certame_do_portal(next(e for e in EVS if e['id'] == 12), [])['documentos'] == []
    assert not cesgranrio._util({'documentos': [{'tipo': 'gabarito_definitivo'}]})


def test_wp_bb_legado_storage_ashx():
    html = fixture('cesgranrio_wp_bb.html')
    c = cesgranrio.certame_do_wp(html, 'https://www.cesgranrio.org.br/concurso/banco-do-brasil-bb-01-2022/',
                                 'banco-do-brasil-bb-01-2022')
    t = por_tipo(c['documentos'])
    assert len(t['caderno']) == 5 and len(t['gabarito_preliminar']) == 4 and len(t['gabarito_definitivo']) == 3
    assert c['ano'] == 2022 and c['nome'].startswith('Banco do Brasil')
    assert all(d['url'].startswith('https://inscricao.cesgranrio.com.br/storage.ashx?file=pdf/') for d in c['documentos'])
    assert cesgranrio._util(c)


def test_wp_texto_so_com_cargo_usa_o_nome_do_arquivo():
    base = 'https://inscricao.cesgranrio.com.br/storage.ashx?file=pdf/caixa0121/provas/'
    html = (f'<h1>Caixa 2021</h1><a href="{base}caixa0121_gabarito_tb.pdf">TÉCNICO BANCÁRIO NOVO</a>'
            f'<a href="{base}caixa0121_prova_tb.pdf">TÉCNICO BANCÁRIO NOVO</a>'
            f'<a href="{base}caixa0121_edital.pdf">EDITAL Nº 1</a>')
    c = cesgranrio.certame_do_wp(html, 'https://www.cesgranrio.org.br/concurso/caixa-1-2021/', 'caixa-1-2021')
    assert sorted(d['tipo'] for d in c['documentos']) == ['caderno', 'gabarito_preliminar']
    assert c['documentos'][0]['cargo'] == 'TÉCNICO BANCÁRIO NOVO'


def test_links_de_concursos_ignora_vestibular_e_repetidos():
    h = ('<a href="https://www.cesgranrio.org.br/concurso/bndes/">x</a><a href="https://www.cesgranrio.org.br/concurso/bndes/">y</a>'
         '<a href="https://www.cesgranrio.org.br/concurso/vestibular-puc-rio-2026/">v</a>')
    assert cesgranrio.links_de_concursos(h) == [('bndes', 'https://www.cesgranrio.org.br/concurso/bndes/')]


def test_catalogar_ponta_a_ponta_com_transporte_falso():
    rotas = {
        f'{cesgranrio.API}/PortalEventos?page=1': (200, json.dumps({'data': {'items': EVS, 'hasNextPage': False}}), {'content-type': 'application/json'}),
        f'{cesgranrio.API}/PortalEventoConteudos/publico/19': (200, json.dumps({'data': CONT['19']}), {'content-type': 'application/json'}),
        f'{cesgranrio.API}/PortalEventoConteudos/publico/10': (200, json.dumps({'data': CONT['10']}), {'content-type': 'application/json'}),
        f'{cesgranrio.API}/PortalEventoConteudos/publico/12': (200, json.dumps({'data': []}), {'content-type': 'application/json'}),
        'https://www.cesgranrio.org.br/concursos': (200, '<a href="https://www.cesgranrio.org.br/concurso/banco-do-brasil-bb-01-2022/">BB</a>'),
        'https://www.cesgranrio.org.br/concurso/banco-do-brasil-bb-01-2022/': (200, fixture('cesgranrio_wp_bb.html')),
    }
    cli = Cliente(transporte=TransporteFalso(rotas), intervalo=0, dormir=lambda s: None, tentativas=1)
    certames = cesgranrio.catalogar(cli, {'slug': 'cesgranrio', 'coleta': {}}, log=lambda m: None)
    assert sorted(c['id'] for c in certames) == ['banco-do-brasil-bb-01-2022', 'portal-10', 'portal-19']
