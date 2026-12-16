"""FEPESE: lista oficial na API, site de cada concurso, provas e gabarito definitivo."""
import json

from bancas import fepese
from conftest import TransporteFalso
from rede import Cliente

SITE = 'https://2025cisamosc.fepese.org.br/'
LISTA = [
    {'id': 1, 'date': '2025-10-01T00:00:00', 'title': {'rendered': '2025 &#8211; CISAMOSC &#8211; Edital 1'},
     'content': {'rendered': f'<a href="{SITE}">Edital</a> <a href="https://ssl.fepese.org.br/x">i</a>'}, 'acf': {'link_hotsite': SITE}},
    {'id': 2, 'date': '2020-10-01T00:00:00', 'title': {'rendered': 'Concurso 2012'}, 'acf': [],
     'content': {'rendered': '<a href="http://velho.fepese.org.br">x</a>'}}]
CAPA = '''<a href="?go=download&inline=1&arquivo=Gabarito_Definitivo.pdf">Gabarito Definitivo</a>
<a href="?go=download&inline=1&arquivo=Recursos.pdf">Resultado dos Recursos Provas e Gabarito Preliminar</a>
<a href="https://ssl.fepese.org.br/?go=provas">fora</a><a href="http://2025cisamosc.fepese.org.br/?go=provas&edital=1">Provas e Gabarito Provisório</a>'''
PROVAS = '''<a href="/?go=download&amp;path=2&amp;arquivo=S1.pdf">Contador (S1)</a>
<a href="/?go=download&amp;path=2&amp;arquivo=S1.pdf">Caderno de Prova (S1)</a>
<a href="/?go=download&amp;path=2&amp;arquivo=gabarito_provisorio.pdf">Gabarito Provisório</a>'''


def test_le_a_lista_oficial_e_o_site_do_concurso():
    t = TransporteFalso({fepese.API + '1': (200, json.dumps(LISTA), {'content-type': 'application/json; charset=utf-8'}),
                         SITE: (200, CAPA), SITE + '?go=provas&edital=1': (200, PROVAS)})
    cs = fepese.catalogar(Cliente(transporte=t, intervalo=0, dormir=lambda s: None), {'slug': 'fepese'}, log=lambda *_: None)
    assert [(c['id'], c['orgao'], c['ano']) for c in cs] == [('fepese-2025cisamosc', 'CISAMOSC', 2025)]
    assert [(d['tipo'], d.get('cargo'), d['url'].split('=')[-1]) for d in cs[0]['documentos']] == [
        ('gabarito_definitivo', None, 'Gabarito_Definitivo.pdf'), ('caderno', 'Contador', 'S1.pdf')]


def test_caixa_em_icone_e_titulo_com_numero_de_questoes():
    from extrair import parse_caderno
    q = lambda n, certa: f'{n}.\u2002 Pergunta {n}?\n' + ''.join(
        f'{l}.\t {"Check-square" if l == certa else "SQUARE"}\t Opção {l}.\n' for l in 'abcde')
    cad = parse_caderno('Instruções\nLíngua Portuguesa\t\n2 questões\n' + q(1, 'd') + q(2, 'a') + 'Saúde Pública\t\n1 questão\n' + q(3, 'e'))
    assert cad['marcas'] == {1: 'D', 2: 'A', 3: 'E'}
    assert [[a['texto'] for a in x['alternativas']] for x in cad['questoes']] == [[f'Opção {l}.' for l in 'abcde']] * 3
    assert all(x['textoApoio'] is None for x in cad['questoes'])


def test_contracapa_nao_vira_figura_da_ultima_questao(tmp_path):
    import figuras
    import pymupdf
    d = pymupdf.open()
    cor = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 90, 90), False)
    p = d.new_page()
    p.insert_text((50, 80), '1. Pergunta?')
    p.insert_image(pymupdf.Rect(50, 100, 150, 200), pixmap=cor)
    p.insert_text((50, 230), 'a. um')
    d.new_page().insert_image(pymupdf.Rect(50, 100, 250, 300), pixmap=cor)
    d.save(tmp_path / 'a.pdf')
    assert [len(v) for v in figuras.recortar(tmp_path / 'a.pdf', tmp_path, 'fepese', 'x', {1}).values()] == [1]
