import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / 'ferramentas'))
from juntar_pacotes import juntar  # noqa: E402


def q(prova, certa, alts=('um', 'dois'), **k):
    return {'prova': prova, 'numero': 1, 'disciplina': 'especificos', 'assunto': 'sus', 'areas': ['saude_medio'],
            'enunciado': 'Qual?', 'alternativas': [{'letra': l, 'texto': t} for l, t in zip('AB', alts)],
            'gabarito': certa, 'status': 'publicada', **k}


def pac(*qs):
    return {'assuntos': [], 'provas': [{'url': x['prova']} for x in qs], 'questoes': list(qs)}


def test_embaralhada_publica_so_a_primeira_com_as_areas_de_todas():
    r = juntar([pac(q('p1', 'A')), pac(q('p2', 'B', ('dois', 'um'), areas=['saude_superior']))])['questoes']
    assert [x['status'] for x in r] == ['publicada', 'rascunho']
    assert r[0]['areas'] == ['saude_medio', 'saude_superior']


def test_gabaritos_diferentes_vao_para_revisao_e_contas_diferentes_nao_se_misturam():
    assert [x['status'] for x in juntar([pac(q('p1', 'A'), q('p2', 'B'))])['questoes']] == ['revisao', 'revisao']
    r = juntar([pac(q('p1', 'A', ('x-2', '3')), q('p2', 'A', ('x+2', '3')))])['questoes']
    assert [x['status'] for x in r] == ['publicada', 'publicada']


def test_copia_em_revisao_segura_as_outras():
    r = juntar([pac(q('p1', 'A', status='revisao'), q('p2', 'A'))])['questoes']
    assert [x['status'] for x in r] == ['revisao', 'revisao']
