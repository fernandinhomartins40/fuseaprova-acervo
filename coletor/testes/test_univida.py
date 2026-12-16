from bancas import univida


def test_cargo_da_prova():
    assert univida.cargo_da_prova('Prova Obj 29 TEN - Técnico em Enfermagem Arquivo') == 'Técnico em Enfermagem'
    assert univida.cargo_da_prova('PROVA OBJETIVA - 61-VIG - Vigilante Arquivo') == 'Vigilante'
    assert univida.cargo_da_prova('PROVA OBJETIVA - ZELADOR <p>PROVA OBJETIVA - ZELADOR</p> Arquivo') == 'ZELADOR'
    assert univida.cargo_da_prova('16/05/2024 Edital 015/2024 - Divulgação do GABARITO DEFINITIVO') is None


def test_certame():
    html = ('<h1>Pref Municipal de Iguaraçu</h1><a href="/sistemauploads/a.pdf">Prova Obj 27 PS4 - Psicólogo 40H Arquivo</a>'
            '<a href="/sistemauploads/g.pdf">&gt;&gt; GABARITO DEFINITIVO Arquivo</a>')
    c = univida.certame_da_pagina(html, 'https://www.institutounivida.org.br/concurso/pmiguaracu2024', 'pmiguaracu2024')
    assert c['ano'] == 2024 and c['orgao'] == 'Prefeitura Municipal de Iguaraçu'
    assert [(d['tipo'], d['cargo']) for d in c['documentos']] == [('caderno', 'Psicólogo 40H'), ('gabarito_definitivo', None)]
