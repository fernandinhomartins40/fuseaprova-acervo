"""Adaptadores COPEVE/UFAL e UPENET (HTML reduzido, no formato real lido em 13/12/2026)."""
from bancas import copeve_ufal, upenet

LISTA_COPEVE = '''<a href="index.php?opcao=concurso&idConcurso=605">UFAL - SiSU 2026.1</a>
<a href="index.php?opcao=concurso&idConcurso=3705428">Prefeitura Municipal de Viçosa - 2024</a>
<a href="index.php?opcao=concurso&idConcurso=3705428">repetido</a>
<a href="index.php?opcao=concurso&idConcurso=617">SEMED Maceió - 2026</a>'''

PAGINA_COPEVE = '''<h1>x</h1>
<a href="/sistema/anexos/Pref Vicosa/PROVA - 1. CONTADOR - Tipo 1.pdf">Prova - 1. Contador - Tipo 1</a>
<a href="/sistema/anexos/Pref Vicosa/Prova Tipo 1.pdf">Prova Tipo 1</a>
<a href="/sistema/anexos/Pref Vicosa/Gabaritos Definitivos.pdf">Gabaritos Definitivos - Provas Objetivas</a>
<a href="/sistema/anexos/Pref Vicosa/Gabaritos Preliminares.pdf">Gabaritos Preliminares - Provas Objetivas</a>
<a href="/sistema/anexos/Pref Vicosa/res.pdf">Resultado das Provas Objetivas - Ampla</a>'''

PAGINA_UPENET = '''<title>UPENET | UPE 2026</title>
<a href="Provas_e_gaba/Provas/SUPERIOR/BIBLIOTECARIO.pdf">Bibliotecário</a>
<a href="Provas_e_gaba/GABARITOS DEFINITIVOS/GABARITO DEFINITIVO SUPERIOR.pdf">GABARITO DEFINITIVO - Superior</a>
<a href="Provas_e_gaba/Gabarito preliminar/GABARITO PRELIMINAR SUPERIOR.pdf">GABARITO PRELIMINAR - Superior</a>
<a href="Result/Resultado da prova objetiva.pdf">Resultado da prova objetiva</a>'''


def test_copeve_lista_do_mais_novo_ao_mais_antigo_sem_repetir():
    assert [i for i, _ in copeve_ufal.links_de_certames(LISTA_COPEVE)] == ['3705428', '617', '605']


def test_copeve_certame_cargo_e_gabaritos():
    c = copeve_ufal.certame_da_pagina(PAGINA_COPEVE, 'https://copeve.ufal.br/index.php?x', '3705428',
                                      'Prefeitura Municipal de Viçosa - 2024')
    por_tipo = {(d['tipo'], d['cargo']) for d in c['documentos']}
    assert ('caderno', 'Contador') in por_tipo
    assert ('caderno', 'Prefeitura Municipal de Viçosa - 2024') in por_tipo
    assert ('gabarito_definitivo', None) in por_tipo
    assert {d['tipo'] for d in c['documentos']} == {'caderno', 'gabarito_definitivo', 'gabarito_preliminar'}
    assert c['ano'] == 2024 and not c['nome'].upper().startswith('FAU')


def test_upenet_so_caderno_e_gabaritos():
    c = upenet.certame_da_pagina(PAGINA_UPENET, 'https://www.upenet.com.br/concursos/2026/26_X/', 'x', 'UPE 2026')
    tipos = sorted((d['tipo'], d['cargo']) for d in c['documentos'])
    assert ('caderno', 'Bibliotecário') in tipos
    assert sum(t.startswith('gabarito') for t, _ in tipos) == 2
    assert len(c['documentos']) == 3  # o resultado não entra
    assert c['ano'] == 2026
