import pymupdf
import pytest

import provas_cebraspe as ce

GAB = """            GABARITOS    OFICIAIS  DEFINITIVOS
         Obs.: ( X ) item anulado.
              Item   1     2       3       4       0
          Gabarito   E     C       X       C       0
"""


def _pdf(caminho):
    doc = pymupdf.open()
    capa = doc.new_page()
    capa.insert_text((60, 300), 'LEIA COM ATENÇÃO AS INSTRUÇÕES ABAIXO.')
    capa.insert_text((42, 330), '1 Confira seus dados na Folha de Respostas.')
    capa.insert_text((42, 350), '2 Não leve o caderno.')
    p = doc.new_page()
    y = 80
    def linha(x, t):
        nonlocal y
        p.insert_text((x, y), t, fontsize=9)
        y += 12
    linha(28, 'Texto CB1A1')
    y += 8
    linha(40, 'Primeiro parágrafo do texto de apoio, com recuo')
    linha(28, 'na primeira linha e o resto na margem.')
    linha(28, 'Com base no texto CB1A1, julgue os itens a seguir.')
    linha(28, '1 O texto tem recuo.')
    linha(46, 'E continua recuado.')
    linha(28, '2 O segundo item.')
    y += 10
    linha(40, 'Uma situação hipotética nova, com o primeiro')
    linha(28, 'parágrafo recuado como nos textos.')
    linha(28, 'Nessa situação, julgue os próximos itens.')
    linha(28, '3 Item anulado.')
    y = 80
    for x, t in ((303, 'Acerca do texto CB1A1, julgue o item seguinte.'), (303, '4 Outro item'), (321, 'em duas linhas.')):
        p.insert_text((x, y), t, fontsize=9)
        y += 12
    doc.save(caminho)


def test_gabarito_diz_o_tipo():
    tipo, g = ce.gabarito(GAB)
    assert tipo == 'item' and g[1]['letra'] == 'B' and g[2]['letra'] == 'A' and g[3]['anulada'] and 0 not in g
    tipo, g = ce.gabarito('Questão  21 22 23 0\nGabarito  E B X 0\n')
    assert tipo == 'questao' and g[21]['letra'] == 'E' and g[23]['anulada']
    assert ce.gabarito('1 A\n2 B\n') is None
    with pytest.raises(ce.ErroCebraspe):
        ce.gabarito('Item 1 2\nGabarito C D\n')


def test_caderno_certo_errado(tmp_path):
    cam = tmp_path / 'p.pdf'
    _pdf(cam)
    qs = ce.caderno(cam, 'item', [1, 2, 3, 4])
    assert [q['numero'] for q in qs] == [1, 2, 3, 4]
    assert qs[0]['enunciado'] == 'Com base no texto CB1A1, julgue os itens a seguir.\n\nO texto tem recuo. E continua recuado.'
    assert qs[0]['textoApoio'].startswith('Texto CB1A1') and 'Folha de Respostas' not in qs[0]['textoApoio']
    assert qs[1]['enunciado'].endswith('O segundo item.')  # o parágrafo recuado seguinte não gruda no item
    assert qs[2]['textoApoio'].startswith('Uma situação hipotética nova')
    assert qs[3]['textoApoio'].startswith('Texto CB1A1')  # o comando cita o texto, que volta como apoio
    assert qs[3]['enunciado'].endswith('Outro item em duas linhas.')
    assert [a['texto'] for a in qs[0]['alternativas']] == ['Certo', 'Errado']
    with pytest.raises(ce.ErroCebraspe):
        ce.caderno(cam, 'item', [1, 2, 3, 4, 5])


def test_multipla_escolha(tmp_path):
    doc = pymupdf.open()
    p = doc.new_page()
    linhas = [(51, 'Questão 1 <X1>'), (28, 'A respeito do texto, qual é a opção'), (28, 'A correta?'),
              (28, 'A primeira opção, longa,'), (42, 'com continuação.'), (28, 'B segunda.'), (28, 'C terceira.'),
              (28, 'D quarta.'), (28, 'E quinta.'), (51, 'Questão 2'), (28, 'Gráficos:'), (28, 'A'), (28, 'B')]
    for k, (x, t) in enumerate(linhas):
        p.insert_text((x, 80 + 12 * k), t, fontsize=9)
    cam = tmp_path / 'm.pdf'
    doc.save(cam)
    q1, q2 = ce.caderno(cam, 'questao', [1, 2])
    assert q1['enunciado'] == 'A respeito do texto, qual é a opção A correta?'
    assert q1['alternativas'][0]['texto'] == 'primeira opção, longa, com continuação.' and len(q1['alternativas']) == 5
    assert q2['alternativas'] == []  # alternativas em imagem: só esta questão fica de fora
