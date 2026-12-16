import pymupdf
import pytest

import pdf
from extrair import parse_caderno
from gabarito import parse_gabarito


def gerar(caminho, paginas, senha=None, colunas=False):
    doc = pymupdf.open()
    for linhas in paginas:
        p = doc.new_page(width=595, height=842)
        if colunas:
            meio = len(linhas) // 2
            for i, l in enumerate(linhas[:meio]):
                p.insert_text((40, 60 + i * 16), l, fontsize=10)
            for i, l in enumerate(linhas[meio:]):
                p.insert_text((320, 60 + i * 16), l, fontsize=10)
        else:
            for i, l in enumerate(linhas):
                p.insert_text((40, 60 + i * 16), l, fontsize=10)
    kw = {'encryption': pymupdf.PDF_ENCRYPT_AES_256, 'user_pw': senha, 'owner_pw': senha} if senha else {}
    doc.save(caminho, **kw)
    return caminho


ALT = ['A) um.', 'B) dois.', 'C) tres.', 'D) quatro.', 'E) cinco.']


def test_caderno_em_ordem_de_leitura(tmp_path):
    linhas = ['CARGO: AGENTE ADMINISTRATIVO', '01. Primeira pergunta?', *ALT, '02. Segunda pergunta?', *ALT]
    t, ocr = pdf.texto(gerar(tmp_path / 'c.pdf', [linhas]))
    assert not ocr
    r = parse_caderno(t)
    assert r['cargo'] == 'AGENTE ADMINISTRATIVO'
    assert [q['numero'] for q in r['questoes']] == [1, 2]
    assert r['questoes'][1]['alternativas'][4]['texto'] == 'cinco.'


def test_duas_colunas(tmp_path):
    esquerda = ['01. Pergunta da esquerda?', *ALT, '', '', '']
    direita = ['02. Pergunta da direita?', *ALT, '', '', '']
    linhas = esquerda + direita
    t, _ = pdf.texto(gerar(tmp_path / 'c2.pdf', [linhas] * 1, colunas=True))
    assert t.index('Pergunta da esquerda') < t.index('Pergunta da direita')
    assert [q['numero'] for q in parse_caderno(t)['questoes']] == [1, 2]


def test_gabarito_em_layout(tmp_path):
    linhas = ['GABARITO DEFINITIVO', '101 - AGENTE ADMINISTRATIVO',
              '1   2   3   4   5', 'A   B   *   D   E']
    t, _ = pdf.texto(gerar(tmp_path / 'g.pdf', [linhas]), layout=True)
    r = parse_gabarito(t)
    assert r['definitivo']
    resp = r['gabaritos'][0]['respostas']
    assert resp[1]['letra'] == 'A' and resp[3]['anulada'] and resp[5]['letra'] == 'E'


def test_pdf_protegido_e_ilegivel(tmp_path):
    with pytest.raises(pdf.ErroPdf, match='senha'):
        pdf.texto(gerar(tmp_path / 's.pdf', [['oi']], senha='x'))
    (tmp_path / 'ruim.pdf').write_bytes(b'%PDF-1.4 lixo')
    with pytest.raises(pdf.ErroPdf):
        pdf.texto(tmp_path / 'ruim.pdf')


def test_escaneada_sem_ocr(tmp_path, monkeypatch):
    caminho = gerar(tmp_path / 'vazia.pdf', [[], []])
    with pytest.raises(pdf.ErroPdf, match='OCR desligado'):
        pdf.texto(caminho, permitir_ocr=False)
    monkeypatch.setattr(pdf, 'tem_tesseract', lambda: False)
    with pytest.raises(pdf.ErroPdf, match='tesseract'):
        pdf.texto(caminho)
    monkeypatch.setattr(pdf, 'tem_tesseract', lambda: True)
    monkeypatch.setattr(pdf, '_ocr_pagina', lambda p: 'texto do ocr')
    assert pdf.texto(caminho) == ('texto do ocr\ftexto do ocr', True)


def test_texto_sobreposto(tmp_path):
    import pymupdf
    import pdf

    def gerar(nome, dobrar):
        doc = pymupdf.open()
        for _ in range(3):
            p = doc.new_page()
            for i in range(30):
                p.insert_text((40, 40 + 20 * i), f'Linha {i} de um texto de prova qualquer.', fontsize=10)
                if dobrar and i % 2:
                    p.insert_text((40, 40 + 20 * i), f'Linha {i} de', fontsize=10)
        doc.save(tmp_path / nome)
        return tmp_path / nome

    assert pdf.sobreposto(gerar('ruim.pdf', True))
    assert not pdf.sobreposto(gerar('bom.pdf', False))


def test_ligadura_fi_fl_partida():
    assert pdf.ligaduras('a fi nalidade, identifi cação e refl exão') == 'a finalidade, identificação e reflexão'
    assert pdf.ligaduras('o wi-fi está') == 'o wi-fi está'
    assert pdf.ligaduras('signi\ufb01 cativa') == 'significativa'
    assert pdf.ligaduras('comuni\xad \n cação em\n ciência') == 'comunicação em\n ciência'


def test_texto_justificado_junta_as_palavras_da_mesma_linha(tmp_path):
    import pymupdf
    d = pymupdf.open(); p = d.new_page()
    for y, palavras in ((80, 'O Serviço de Proteção Social'.split()), (95, 'integra o SUAS no município'.split())):
        for i, w in enumerate(palavras):
            p.insert_text((40 + i * 75, y), w)
    d.save(tmp_path / 'a.pdf')
    assert 'O Serviço de Proteção Social\nintegra o SUAS no município' in pdf.texto(tmp_path / 'a.pdf', permitir_ocr=False)[0]
