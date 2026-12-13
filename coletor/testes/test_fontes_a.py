"""Fontes ligadas na rodada A: FGV, Cebraspe (API JSON) e Estude Grátis (agregador)."""
import json

from bancas import cebraspe, estudegratis, fgv

FGV = '''<html><h1>Concurso Público SES TO</h1>
<a href="/sites/default/files/concursos/administrador-hospitalar-cns001-tipo-1.pdf">Prova Objetiva – Administrador Hospitalar</a>
<a href="/sites/default/files/concursos/tjgo-discursiva.pdf">Prova Discursiva</a>
<a href="/sites/default/files/concursos/gabarito-definitivo-ses-to.pdf">Gabarito Oficial Definitivo da Prova Objetiva</a>
<a href="/sites/default/files/concursos/gab-prel.pdf">Gabarito Oficial Preliminar da Prova Objetiva</a>
<a href="/sites/default/files/concursos/comunicado.pdf">COMUNICADO</a></html>'''


def test_fgv_so_prova_objetiva_e_gabarito():
    c = fgv.certame_fgv(FGV, 'https://conhecimento.fgv.br/concursos/sesto26', 'sesto26')
    tipos = sorted(d['tipo'] for d in c['documentos'])
    assert tipos == ['caderno', 'gabarito_definitivo', 'gabarito_preliminar']
    assert c['bancaNome'] == 'FGV' and c['ano'] == 2026
    assert next(d for d in c['documentos'] if d['tipo'] == 'caderno')['cargo'] == 'Administrador Hospitalar'


def test_fgv_sem_caderno_fica_fora():
    html = '<h1>X</h1><a href="/a/gab.pdf">Gabarito Oficial Definitivo da Prova Objetiva</a>'
    assert fgv.certame_fgv(html, 'https://conhecimento.fgv.br/concursos/x23', 'x23')['documentos'] == []


CEB_LISTA = json.dumps([{'faseEvento': 'Encerrados', 'eventos': [
    {'eventoURL': 'ABIN_17', 'eventoAno': 2017}, {'eventoURL': 'AEB_24', 'eventoAno': 2024}]}])
CEB_DET = {'arquivosGabarito': [
    {'tipoExtensaoArquivo': '_.pdf', 'nomeArquivo': '051_AEB_24_001_01.pdf', 'isGuid': False,
     'descricaoArquivo': 'PROVA OBJETIVA – CONHECIMENTOS ESPECÍFICOS – CARGO 1'},
    {'tipoExtensaoArquivo': '_.pdf', 'nomeArquivo': 'Gab_Definitivo_051_AEB_24_001_01.pdf', 'isGuid': False,
     'descricaoArquivo': 'GABARITO DEFINITIVO – CONHECIMENTOS ESPECÍFICOS – CARGO 1'},
    {'tipoExtensaoArquivo': '_.pdf', 'nomeArquivo': 'x.pdf', 'isGuid': False,
     'descricaoArquivo': 'PROVA E GABARITO DEFINITIVO – CARGO 2'},
    {'tipoExtensaoArquivo': '_.pdf', 'nomeArquivo': 'd.pdf', 'isGuid': False,
     'descricaoArquivo': 'PADRÃO DEFINITIVO DE RESPOSTAS - PROVA DISCURSIVA - CARGO 1'}]}


def test_cebraspe_eventos_mais_recentes_primeiro():
    assert [e['eventoURL'] for e in cebraspe.eventos_encerrados(CEB_LISTA)] == ['AEB_24', 'ABIN_17']


def test_cebraspe_pares_por_bloco_e_url_do_cdn():
    c = cebraspe.certame_do_evento({'eventoURL': 'AEB_24', 'eventoAno': 2024, 'eventoNomeAbreviado': 'AEB 24'}, CEB_DET)
    assert [(d['tipo'], d['cargo']) for d in c['documentos']] == [
        ('caderno', 'CONHECIMENTOS ESPECÍFICOS – CARGO 1'), ('gabarito_definitivo', 'CONHECIMENTOS ESPECÍFICOS – CARGO 1')]
    assert c['documentos'][0]['url'] == 'https://cdn.cebraspe.org.br/concursos/AEB_24/arquivos/051_AEB_24_001_01.pdf'
    assert c['bancaNome'] == 'Cebraspe'


EG = '''<html><h1>Prova Administrador - TJ-SP - 2019</h1>
<p>A Prova Administrador - TJ-SP - 2019 foi Aplicada em 03/02/19 pela banca Vestibular da Universidade
Estadual Paulista - VUNESP - VUNESP no ano de 2019. Para o cargo de Administrador - TJ-SP.</p>
<a href="/images/provas/edital-prova-administrador-tj-sp-2019.pdf">Edital</a>
<a href="/images/provas/prova-administrador-tj-sp-2019.pdf">Prova</a>
<a href="/images/provas/gabarito-prova-administrador-tj-sp-2019.pdf">Gabarito</a></html>'''


def test_estudegratis_links_e_certame():
    lista = '<a href="/provas/prova-a-2019">a</a><a href="/provas/prova-a-2019">a</a><a href="/provas/pagina/2">2</a>'
    assert [i for i, _ in estudegratis.links_de_provas(lista)] == ['prova-a-2019']
    c = estudegratis.certame_da_prova(EG, 'https://www.estudegratis.com.br/provas/prova-administrador-tj-sp-2019',
                                      'prova-administrador-tj-sp-2019')
    assert c['bancaNome'] == 'VUNESP' and c['ano'] == 2019
    assert sorted(d['tipo'] for d in c['documentos']) == ['caderno', 'edital', 'gabarito_preliminar']


def test_cebraspe_junta_todas_as_fases_sem_repetir_evento():
    lista = json.dumps([
        {'faseEvento': 'Em Andamento', 'eventos': [{'eventoURL': 'PF_25', 'eventoAno': 2025}]},
        {'faseEvento': 'Encerrados', 'eventos': [{'eventoURL': 'INSS_22', 'eventoAno': 2022}, {'eventoURL': 'INSS_22', 'eventoAno': 2022},
                                                 {'eventoURL': 'PF_21', 'eventoAno': 2021}]}])
    assert [e['eventoURL'] for e in cebraspe.eventos_encerrados(lista)] == ['PF_25', 'INSS_22', 'PF_21']
