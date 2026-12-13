import pytest

from conftest import fixture
from gabarito import (ErroGabarito, bloco_equivale, bloco_serve, escolher_gabarito, interpretar_token,
                      parse_gabarito, palavras_parecidas)


def test_gabarito_em_blocos_com_legenda():
    r = parse_gabarito(fixture('gabarito_definitivo.txt'))
    assert r['definitivo'] and not r['preliminar']
    assert [g['cargo'] for g in r['gabaritos']] == ['AGENTE ADMINISTRATIVO', 'AUXILIAR DE SERVIÇOS GERAIS']
    g = r['gabaritos'][0]['respostas']
    assert g[1]['letra'] == 'A' and g[5]['anulada'] and g[7]['letra'] == 'B' and g[7]['alterada']
    assert len(g) == 8


def test_gabarito_em_pares_e_preliminar():
    r = parse_gabarito(fixture('gabarito_pares.txt'))
    g = r['gabaritos'][0]
    assert g['cargo'] == 'TÉCNICO EM ENFERMAGEM'
    assert g['respostas'][6]['anulada'] and g['respostas'][7]['letra'] == 'C'
    assert parse_gabarito(fixture('gabarito_preliminar.txt'))['preliminar']


INSTITUTO_MAIS = '''PREFEITURA MUNICIPAL DE EXEMPLO
COMUNICADO DE DIVULGAÇÃO DO GABARITO FINAL E DEFINITIVO DA PROVA OBJETIVA
CONCURSO PÚBLICO – EDITAL Nº 01/2026

101 – Auxiliar de Odontologia
1  2  3  4  5  6  7  8  9  10
B  C  A  *  D  B  C  A  C  D
Questão 4 anulada e ponto atribuído a todos os candidatos presentes à prova.

202 – Agente Administrativo
1  2  3  4  5  6  7  8  9  10
A  A  B  B  C  C  D  D  E  E
'''


def test_formato_instituto_mais():
    r = parse_gabarito(INSTITUTO_MAIS)
    assert r['definitivo']
    assert [(g['codigo'], g['cargo']) for g in r['gabaritos']] == [
        ('101', '101 – Auxiliar de Odontologia'), ('202', '202 – Agente Administrativo')]
    assert r['gabaritos'][0]['respostas'][4] == {'letra': None, 'anulada': True, 'alterada': False, 'bruto': '*'}
    assert escolher_gabarito(r, codigo='202')['codigo'] == '202'
    assert escolher_gabarito(r, cargo='Auxiliar de Odontologia')['codigo'] == '101'


def test_escolha_por_cargo():
    r = parse_gabarito(fixture('gabarito_definitivo.txt'))
    assert escolher_gabarito(r, 'Agente Administrativo')['cargo'] == 'AGENTE ADMINISTRATIVO'
    assert escolher_gabarito(r, 'Aux. de Serviços Gerais')['cargo'] == 'AUXILIAR DE SERVIÇOS GERAIS'
    with pytest.raises(ErroGabarito):
        escolher_gabarito(r, 'Médico')
    with pytest.raises(ErroGabarito):
        escolher_gabarito(r)


def test_palavras_e_blocos():
    assert palavras_parecidas('OBSTRETA', 'OBSTETRA')
    assert not palavras_parecidas('AUXILIAR', 'AUXILIO')
    assert bloco_serve('TÉC. EM ENFERMAGEM', 'Técnico em Enfermagem')
    assert not bloco_serve('AGENTE DE TRÂNSITO', 'Agente Comunitário de Saúde')
    assert bloco_equivale('PROFESSOR', 'Professor 20h') and not bloco_equivale('PROFESSOR ARTE', 'Professor 20h')


def test_tokens():
    assert interpretar_token('ANULADA')['anulada']
    assert interpretar_token('**C')['alterada']
    assert interpretar_token('Z') is None
