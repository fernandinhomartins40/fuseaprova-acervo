"""Ponta a ponta com um site falso: catálogo -> download -> extração -> lote, e os casos de erro."""
import json

import pymupdf

import coletor
from conftest import TransporteFalso
from rede import Cliente, ErroRede

BASE = 'https://banca.exemplo'
ROBOTS = (200, 'User-agent: *\nAllow: /\n', {'content-type': 'text/plain'})
PDF = {'content-type': 'application/pdf'}


def pdf_bytes(linhas, imagem_em=None):
    doc = pymupdf.open()
    p = doc.new_page(width=595, height=842)
    y = 60
    for l in linhas:
        p.insert_text((40, y), l, fontsize=10)
        y += 16
        if imagem_em and l.startswith(imagem_em):
            pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 120, 80), False)
            pix.set_rect(pix.irect, (200, 30, 30))
            p.insert_image(pymupdf.Rect(40, y, 200, y + 90), pixmap=pix)
            y += 100
    return doc.tobytes()


CADERNO = pdf_bytes(['PREFEITURA DE TESTE', 'CARGO: AGENTE ADMINISTRATIVO', '',
                     '01. Quanto é 2 + 2?', 'A) 3', 'B) 4', 'C) 5', 'D) 6', 'E) 7', '',
                     '02. Observe a figura abaixo e indique a cor.', 'A) azul', 'B) verde', 'C) vermelho',
                     'D) amarelo', 'E) preto'], imagem_em='02.')
GABARITO = pdf_bytes(['GABARITO DEFINITIVO', 'AGENTE ADMINISTRATIVO', '1    2', 'B    *'])
PRELIMINAR = pdf_bytes(['GABARITO PRELIMINAR', 'AGENTE ADMINISTRATIVO', '1    2', 'B    C'])

PAGINA = f'''<html><h1>Prefeitura de Teste - PR - Concurso 01/2026</h1>
<a href="/arquivos/prova-agente.pdf">Caderno de Questões - Cargo: Agente Administrativo</a>
<a href="/arquivos/gab-def.pdf">Gabarito Definitivo</a>
<a href="/arquivos/gab-pre.pdf">Gabarito Preliminar</a></html>'''


def rotas(**extra):
    r = {f'{BASE}/robots.txt': ROBOTS,
         f'{BASE}/encerrados': (200, '<a href="/concurso/7">Prefeitura de Teste</a>'),
         f'{BASE}/concurso/7': (200, PAGINA),
         f'{BASE}/arquivos/prova-agente.pdf': (200, CADERNO, PDF),
         f'{BASE}/arquivos/gab-def.pdf': (200, GABARITO, PDF),
         f'{BASE}/arquivos/gab-pre.pdf': (200, PRELIMINAR, PDF)}
    r.update(extra)
    return r


def rodar(raiz, relogio, rotas_, *args):
    logs = []
    cli = Cliente(transporte=TransporteFalso(rotas_), relogio=relogio, dormir=relogio.dormir)
    codigo = coletor.main(['tudo', '--banca', 'teste', *args], raiz=raiz, cliente=cli, log=logs.append)
    return codigo, logs


def ler(raiz, nome):
    return json.loads((raiz / nome).read_text(encoding='utf-8'))


def test_tudo_ponta_a_ponta(raiz, relogio, tmp_path, monkeypatch):
    monkeypatch.setenv('COLETOR_CACHE_DIR', str(tmp_path.parent / (tmp_path.name + '-cache')))
    codigo, logs = rodar(raiz, relogio, rotas())
    assert codigo == 0, logs
    cat = ler(raiz, 'catalogo/teste.json')['certames']
    assert cat[0]['id'] == '7' and cat[0]['uf'] == 'PR'
    fila = ler(raiz, 'FILA.json')
    assert len(fila) == 1 and fila[0]['estado'] == 'extraido', fila
    assert len(fila[0]['sha256Caderno']) == 64 and fila[0]['urlGabarito'].endswith('gab-def.pdf')
    lote = ler(raiz, 'trabalho/teste/lote-001.json')
    url = f'{BASE}/arquivos/prova-agente.pdf'
    assert lote['provas'] == {url: {'cargo': 'Agente Administrativo', 'ano': 2026, 'orgao': 'Prefeitura de Teste'}}
    q1, q2 = lote['questoes']
    assert q1['enunciado'] == 'Quanto é 2 + 2?' and q1['gabaritoOficial'] == 'B' and not q1['anulada']
    assert q1['ocorrencias'] == [{'url': url, 'numero': 1, 'gabarito': 'B', 'anulada': False,
                                  'cargo': 'Agente Administrativo', 'certame': '7'}]
    assert q2['anulada'] and q2['gabaritoOficial'] is None and not q2['conflito']
    assert q2['figuras'] and (raiz / q2['figuras'][0]).exists()
    assert any('figura recortada' in a for a in q2['avisos'])
    banca = next(b for b in ler(raiz, 'bancas.json')['bancas'] if b['slug'] == 'teste')
    assert banca['verificado'] and banca['publica_caderno'] and banca['publica_gabarito_definitivo']
    assert 'Resumo teste' in logs[-1] and '2 questões novas' in logs[-1]
    assert '| teste | 1 | 2 |' in (raiz / 'CUSTO.md').read_text(encoding='utf-8')
    assert not list(raiz.rglob('*.pdf'))  # PDFs só no cache, fora do acervo

    # Repetir não duplica nada.
    codigo, logs = rodar(raiz, relogio, rotas())
    assert codigo == 0 and len(ler(raiz, 'FILA.json')) == 1
    assert sorted(p.name for p in (raiz / 'trabalho' / 'teste').iterdir()) == ['lote-001.json']


def test_mesma_questao_em_outro_caderno_vira_ocorrencia(raiz, relogio, tmp_path, monkeypatch):
    monkeypatch.setenv('COLETOR_CACHE_DIR', str(tmp_path.parent / (tmp_path.name + '-cache')))
    assert rodar(raiz, relogio, rotas())[0] == 0
    pagina = PAGINA.replace('/concurso/7', '/concurso/8').replace('prova-agente', 'prova-agente-tarde')
    r = rotas(**{f'{BASE}/encerrados': (200, '<a href="/concurso/7">a</a><a href="/concurso/8">b</a>'),
                 f'{BASE}/concurso/8': (200, pagina.replace('Concurso 01/2026', 'Concurso 02/2026')),
                 f'{BASE}/arquivos/prova-agente-tarde.pdf': (200, CADERNO, PDF)})
    assert rodar(raiz, relogio, r)[0] == 0
    lote = ler(raiz, 'trabalho/teste/lote-001.json')
    assert len(lote['questoes'][0]['ocorrencias']) == 2
    assert len(lote['provas']) == 2
    assert not (raiz / 'trabalho' / 'teste' / 'lote-002.json').exists()


def test_so_preliminar_fica_sem_definitivo(raiz, relogio, tmp_path, monkeypatch):
    monkeypatch.setenv('COLETOR_CACHE_DIR', str(tmp_path.parent / (tmp_path.name + '-cache')))
    pagina = PAGINA.replace('<a href="/arquivos/gab-def.pdf">Gabarito Definitivo</a>', '')
    assert rodar(raiz, relogio, rotas(**{f'{BASE}/concurso/7': (200, pagina)}))[0] == 0
    fila = ler(raiz, 'FILA.json')
    assert fila[0]['estado'] == 'descoberto' and fila[0]['motivo'] == 'sem definitivo'
    assert not (raiz / 'trabalho').exists()


def test_definitivo_que_contradiz_preliminar_vai_para_revisao(raiz, relogio, tmp_path, monkeypatch):
    monkeypatch.setenv('COLETOR_CACHE_DIR', str(tmp_path.parent / (tmp_path.name + '-cache')))
    prel = pdf_bytes(['GABARITO PRELIMINAR', 'AGENTE ADMINISTRATIVO', '1    2', 'A    C'])
    codigo, _ = rodar(raiz, relogio, rotas(**{f'{BASE}/arquivos/gab-pre.pdf': (200, prel, PDF)}))
    assert codigo == 0
    item = ler(raiz, 'FILA.json')[0]
    assert item['estado'] == 'revisao' and 'contradiz o preliminar' in item['motivo']
    assert 'definitivo contradiz o preliminar' in (raiz / 'PARA-O-DONO.md').read_text(encoding='utf-8')


def test_extracao_ruim_vai_para_revisao(raiz, relogio, tmp_path, monkeypatch):
    monkeypatch.setenv('COLETOR_CACHE_DIR', str(tmp_path.parent / (tmp_path.name + '-cache')))
    gab3 = pdf_bytes(['GABARITO DEFINITIVO', 'AGENTE ADMINISTRATIVO', '1    2    3', 'B    *    A'])
    assert rodar(raiz, relogio, rotas(**{f'{BASE}/arquivos/gab-def.pdf': (200, gab3, PDF)}))[0] == 0
    item = ler(raiz, 'FILA.json')[0]
    assert item['estado'] == 'revisao' and '2 questões extraídas, mas o gabarito tem 3' in item['motivo']


def test_captcha_marca_bloqueada(raiz, relogio):
    captcha = '<html><div class="g-recaptcha"></div>Confirme que você não é um robô</html>'
    codigo, logs = rodar(raiz, relogio, rotas(**{f'{BASE}/encerrados': (200, captcha)}))
    assert codigo == 3
    banca = next(b for b in ler(raiz, 'bancas.json')['bancas'] if b['slug'] == 'teste')
    assert banca['bloqueada'] and 'captcha' in banca['motivo_bloqueio']
    # Bloqueada: "tudo" nem tenta de novo; "catalogar" tenta.
    assert rodar(raiz, relogio, rotas())[0] == 3


def test_erro_do_proxy_nao_marca_bloqueada(raiz, relogio):
    codigo, logs = rodar(raiz, relogio, rotas(**{f'{BASE}/robots.txt': ErroRede(f'{BASE}/robots.txt', 'x', ambiente=True)}))
    assert codigo == 1
    banca = next(b for b in ler(raiz, 'bancas.json')['bancas'] if b['slug'] == 'teste')
    assert not banca.get('bloqueada')


def test_uso(raiz):
    assert coletor.main(['tudo', '--banca', 'nao-existe'], raiz=raiz, log=lambda *_: None) == 2
    assert coletor.main(['voar', '--banca', 'teste'], raiz=raiz, log=lambda *_: None) == 2
